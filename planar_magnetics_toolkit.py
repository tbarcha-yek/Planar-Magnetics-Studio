#!/usr/bin/env python3
"""
TOOLKIT VERSION v7.35.0  (__version__ below)
  v7.35.0 Compare routed ER23 operators and refine selected copper layers.
  v7.34.1 Recover verified per-body losses from serial Elmer 3D field output.
  v7.34.0 Add adaptive Elmer 3D conductor-edge refinement and convergence checks.
  v7.33.0 Add optional Elmer 3D routed boards with physical barrels and wall terminals.
  v7.32.0 Add optional Elmer 3D ring studies with separate ER return legs.
  v7.31.0 Add optional Elmer harmonic ring studies and independent checks.
  v7.30.0 Add waveform-aware core loss, opt-in field calculations, terminal
      and bondline cautions, and independent mesh-sensitivity checks.
  v7.29.0 Refine the angular magnetic return and preserve phase in the
      PCB and lead loss split for quadrature excitation.
  v7.28.1 Draw a native Maxwell Circuit page per winding, verify its exported
      netlist before attachment and provide the same wiring as an SVG preview.
  v7.28.0 Maxwell external circuits and per-foil current and loss validation.
      - Independent solid ring windings, actual series/parallel connections,
        one driven port, open passive ports and saved-field comparison.
  v7.27.0 Model transverse copper currents and their return paths at foil edges.
  v7.26.0 Use the same 3D ferrite return for matched halves with or without a gap or bondline.
  v7.25.0 Finite yoke response, extended pad fields and coupled boundary leads.
  v7.24.0 Per-harmonic field losses and distributed foil RLC networks.
  v7.23.0 Studio terminal comparisons use the winding port and regional loss matrices.
  v7.22.0 Resolve narrow foil slits, correct air-core returns, loss reporting and Q3D references.
  v7.21.0 Cylindrical layers, 3D return potential and coupled foil currents.
  v7.20.0 Couple horseshoe sheet currents to individual pad and via paths.
  v7.19.0 Export matched jumper, boundary-lead and closed-foil Maxwell Eddy Current models.
  v7.18.5 Scope Maxwell messages to the newly saved case before importing its geometry.
  v7.18.4 The transient pad-port model embeds the foils in one routed laminate and checks the first mesh.
  v7.18.3 The pad-port exporter verifies scalar ferrite properties with AEDT's IronPython binding.
  v7.18.2 The transient pad-port layout includes the ferrite and supports a validation-only run.
  v7.18.1 The transient Maxwell export builds each pad-port test directly in its own project.
  v7.18.0 Maxwell pad ports support transient A-Phi sinusoidal extraction in AEDT 2024 R2.
  v7.17.0 Maxwell AC magnetic export adds differential pad ports for
        device-level winding matrices and direct shorts.
  v7.16.0 Optional finite horseshoe sheets resolve in-plane AC current
        redistribution and report regional foil losses under the selected drive.
  v7.15.0 Short-circuit analysis adds a top-fed board model and separates
  estimated copper loss in the Maxwell closure from loss inside the board.
  v7.14.0 The AC analysis compares coupled analytical foil and 2D solutions,
        reports shorted-port impedance and resolves spacer magnetic energy.
  v7.13.0 AC resistance matrices use a coupled axisymmetric winding-field
        and parallel-branch solve. The 1D layer solution remains selectable.
  v7.12.0 A single KiCad export keeps the original device and optionally
        opens both solder-mask layers at its IN and OUT terminal lands.
  v7.11.1 The KiCad test board lengthens each terminal arm along its own
        sides and centers the external plated hole on its new rounded end.
  v7.11.0 Native winding arcs for KiCad, DXF and Ansys. The KiCad test
        board brings each winding end to one numbered external plated hole.
        Its terminal sheets connect directly to this hole. Intermediate
        turns retain their plated links. The Allegro exporter is retired.
  v7.10.1 CORRECTIONS FROM THE INDEPENDENT ENGINEERING AUDIT OF v7.10.0.
        No new analysis. Every item started from a fixture of the audit,
        and each fixture is now a test (test_audit_7101.py).
        COPPER LOSS OF A WAVEFORM. copper_loss_waveforms() summed the
        harmonics up to 20 MHz, 200 at most, and stopped. A narrow pulse
        has most of its AC current beyond them, and that part cost
        nothing: forward pulses of 5.7 ns at 350 kHz, 1 A and 2.5 A RMS,
        showed 12.47 mW where the same RMS dissipates 29.33 mW in the DC
        resistance alone. The AC current squared that the sum does not
        hold is now billed at the resistance of its top harmonics (the
        larger of the loss-weighted resistance of the top tenth and the
        skin-only resistance at the top harmonic). The result carries the
        share resolved ("ac_resolved") and the watts billed for the rest
        ("P_ac_rest_W"). Below 95 % resolved the copper loss is a lower
        estimate ("copper_lower_estimate"): amber badge, a caution, a
        note. The three guide points resolve 98.8 % or more and rise by
        0.14, 3.22 and 0.0001 mW.
        CURRENTS AND VOLT-SECONDS. A winding's waveform was scaled to any
        RMS entered. ideal_winding_waveforms() returns "mismatch": an
        inductor, or a flyback primary, whose RMS is below the least its
        own volt-second ramp allows, ripple * sqrt(D / 3); and a
        continuous flyback whose windings do not take over at switch-off
        the ampere-turns the primary holds (10 %), with the RMS that
        fits when there is one other winding. operating_point() returns
        "currents_ok". A mismatch gives an amber badge ahead of any pass
        and stands first in the status line, the Results and the report.
        The numbers are still computed.
        START FLUX. Zero start flux is assumed for forward pulses and
        sines on an ungapped transformer only. A flyback or ripple
        waveform on an ungapped core has a swing and no peak until a
        start flux is entered ("flux_basis" "unknown").
        Q3D LAYER MATRIX, THE FILE. read_capacitance_matrix() refuses a
        table under another quantity's title, or with L, R or G units and
        no capacitance unit, and a matrix no set of conductors can have
        (a negative diagonal, a row sum or an eigenvalue below -2 % of
        scale). A file that states no unit needs one from the caller
        (unit_required=True, which the app sets). The toolkit's own
        expected file read back is recognised ("origin" "expected") and
        is labelled as not a solve in the report, the tiles, the chart
        and the tables.
        Q3D LAYER MATRIX, THE REFERENCE. The paths from every layer to
        the reference (ground nets and the solver's far boundary) were
        struck out of the values seen from outside. That holds for a
        grounded reference. A floating one carries no net charge and
        couples the layers in series: 10 pF between two windings and
        20 pF from each to one isolated conductor is 20 pF across the
        windings, and 10 pF was shown. reduce_layer_capacitance(
        reference="floating" | "grounded"), floating by default,
        eliminates a floating reference at zero net charge;
        core="grounded" makes the core part of the reference. The window
        asks for both and every output says which was used.
        INDUCTANCE TOLERANCE. The band of the magnetizing inductance took
        the material's mu_i tolerance. A finished set has its own in the
        catalog: ER23/3.6/13 in 3F36 is +/-25 %, 16.875 to 28.125 uH for
        three turns where 18 to 27 was printed. inductance_tolerance()
        uses the set's tolerance when the catalog gives one and carries
        it through a gap by varying mu_i and A_L0 together, so a small
        gap no longer closes the band. Coupling prints the band for every
        design.
        FLUX BAR. The Operating point bar printed the peak at A_e beside
        a percentage taken at A_min (108 % beside 485 / 510 mT). Both
        are at the smallest section, marked "at A_min" where it is the
        smaller one.
        THREE WINDINGS. The three-leg leakage star can have a negative
        leg large enough that the assembled matrix is not passive, and
        coupling() stopped on it. It now gives way to the window-energy
        matrix of leakage_matrix(), the form four windings use
        ("leakage_fallback"), keeps a gap sweep in one form, and the
        LTspice and Maxwell exports follow. Pair leakages are unchanged.
        The pair leakage table states its termination: equal and
        opposite ampere-turns in the pair, the others open.
        MAXWELL EDDY SCRIPT. Every source stood at 0 degrees. With sheets
        on start axes other than the toolkit's own, a primary and a
        secondary could then circulate the same way.
        maxwell_drive_phases() reads the sense of each winding from its
        sheets and sets 180 degrees where they call for it; scripts on
        the toolkit's own axes are unchanged. The voltage-drive note
        names the inductance its currents rest on and gives the figure
        on the catalog A_L beside it. A note lists the sweep points
        outside the band of the one core-loss coefficient set.
        LTSPICE. The decade sweep stepped over the first parallel
        resonance (169.8 kohm sampled, 199.7 Mohm at the peak). The bench
        carries a commented linear sweep around each estimated resonance.
        The charge on the isolation capacitor is given as a magnitude
        with its sign stated. Files are staged and moved into place: a
        failed export leaves the earlier files whole.
        KICAD. A zone refill under KiCad's default copper-to-edge
        clearance took 4.09 % of the copper off the three example boards.
        kicad_design_rules() derives the rule from the artwork (0.29 mm
        for 0.300 mm as drawn). export_kicad() writes it to a .kicad_pro
        beside the board when there is none, and into the title block.
        CUT-OUT AS ROUTED. The junction of the leg-tip flat and the
        window arc is drawn sharp; a cutter of the corner radius leaves a
        fillet there. Derived.core_fit_routed_mm is the core clearance
        against that fillet: ER23 with R0.60, 0.0595 mm for 0.0750 mm as
        drawn. Interference as routed is an error that names it. The
        verdict on the fit is still the drawn figure.
        CORE-FACE CAPACITANCE. Blank outer layers between the last copper
        and the core face were counted as air. They are board in series
        with the air: lower face of the forward example 2.333 pF for
        1.963 pF, C_iso +0.003 %. The loss tangent applies to the part of
        each capacitance that lies in the board ("C_lossy_pF",
        "C_iso_lossy_pF"); a capacitance wholly in air has no R_p.
        CATALOG. EEQ 25 and EIQ 25 take the A_L of the TDK data sheet of
        10/22 (two EQ halves in N87: 5400 nH for 4700), and N95 is
        added. Their geometry is unchanged.
        CHANGED RESULTS against v7.10.0: the operating-point copper loss
        (the rest of the harmonic sum), its badges and cautions; Q3D
        layer reductions with a path to the reference; inductance bands;
        coupling of a three-winding design whose star is not passive;
        capacitances of a board with blank outer layers, and every R_p
        of a capacitance with a part in air; EEQ 25 and EIQ 25
        inductances; comment lines of Maxwell and LTspice files; the
        KiCad title block and project file. DC and AC resistance, the
        copper matrix, the verdicts of the via check and all artwork
        geometry are unchanged, and settings files load as before.
        NOT RUN for this release: AEDT (Maxwell, Q3D), LTspice, KiCad,
        Allegro. No result has been compared with hardware.
  v7.10.0 THE COPPER RESISTANCE MATRIX, AND THE DRIVE BESIDE EVERY AC
        RESISTANCE.
        WHY: the AC resistance report gave one effective resistance per
        winding and did not say for which currents. They were the
        normalized balanced set (1 A in the primaries, the secondaries
        carrying the ampere-turns that cancel them), so the 12.97 mohm of
        a primary was not what it shows driven alone. The reporting audit
        of v7.8.0 asked for the drive beside every number and for the
        full matrix.
        THE MATRIX. At one frequency the layer model is a quadratic form
        in the winding currents, P = I^H R I. ac_resistance_matrix()
        builds R directly from the layers, N x N for one winding or more:
        symmetric, positive semidefinite, exact for the model, with no
        excitation solved. R_ii is winding i driven alone with the others
        open; R_ij says how two fields add. "regions_ohm" holds one
        matrix per winding for the heat that lands in its own copper,
        which a port matrix alone cannot say. matrix_copper_loss() applies
        them to any drive, signed or as phasors: watts and effective
        resistance per winding, the total, and its diagonal and pair
        terms. An open winding still heats and has no effective
        resistance (None, not zero).
        THE RETURN OF A NET MMF IN THE MATRIX. Every entry is a drive
        with a net MMF. ac_open_r_matrix(), which feeds the Q3D reference
        file, still counted that MMF from zero at the top face, the rule
        v7.9.1 replaced in ac_resistance(). It is now a wrapper on
        ac_resistance_matrix() and returns the net MMF through the core
        (mmf_return="core", with gap_mm, t_adh_um, mat and the board
        position), accepts one winding, and gives the earlier values with
        mmf_return="face". The two rules differ by terms that contain the
        turns vector, so every balanced result is the same under both:
        the forward example's R11 goes from 19.005 to 13.211 mohm and its
        loss at +1 A and -2.5 A stays 29.4288 mW. With twin core halves
        and a centered board the matrix no longer changes when the stack
        is listed upside down.
        THE Q3D REFERENCE FILE AND decompose_q3d_acr() use the same rule,
        for the model as drawn: mmf_return_above(mating="ideal") places
        the return in a set whose faces touch, where only a gap or
        bondline that is entered makes a joint, as the inductances in
        that file already assume. The open-net entries in the file
        change; its c'Rc line does not.
        THE REPORT. render_acr_fig(winding_currents=...) takes the drive
        (acr_drive(): None is the normalized balanced set, or 1 A in an
        inductor's only winding; zero leaves a winding open) and returns
        it with the matrix, the sweep curves and a text report
        (ac_resistance_report()). In the app the AC resistance window
        has a current field per winding and two views, Winding losses
        and R matrix.
        LIMITS. One-dimensional, like ac_resistance(): gap-fringe loss,
        crowding at slits and tabs and unequal sharing between paralleled
        sheets are outside it. An open-winding entry depends on where the
        core takes the net MMF and has more of its loss outside the model
        than a balanced drive has. No entry has been compared with a
        field solve.
        CHANGED RESULTS against v7.9.1: ac_open_r_matrix() (default rule),
        the open-net AC R matrix of the Q3D reference file, and
        decompose_q3d_acr(). ac_resistance(), the operating point, every
        other analysis, every CAD export and every solver script are
        unchanged, and settings files load as before.
        NOT RUN for this release: AEDT, LTspice, KiCad, Allegro.
  v7.9.1 CORRECTIONS FROM THE INDEPENDENT ENGINEERING AUDIT OF v7.8.0, AND
        CAPACITANCE BESIDE THE ADJACENT PLATES.
        INDUCTANCE MATRIX OF FOUR WINDINGS. coupling() fitted one leakage
        leg per winding (a star). Three windings have three pair leakages
        and three legs, so the star is exact. Four have six pairs and four
        legs: the fit missed pairs or was refused. From four windings on
        the leakage is the window-field energy as a matrix in the winding
        currents, leakage_matrix(): G_ij = mu0*(MLT/b_w)*integral(f_i f_j
        dz) with f_i the MMF staircase of winding i alone, and
        L = A_L N N' + G. Every pair leakage and every other set of
        currents whose ampere-turns balance is reproduced exactly, and L
        is positive definite. coupling() returns "leakage_form" ("star" |
        "matrix") and "leakage_H". Two and three windings keep the star,
        unchanged. The LTspice export draws four windings with coupling
        factors, since one inductor per winding cannot hold six pair
        leakages. An analytic reference file that cannot be calculated no
        longer stops a Q3D export: the script is written and the file
        says what is missing.
        A NET MMF RETURNS WHERE THE CORE'S GAP IS. layer_mmf_profile()
        counted MMF from zero at the top face, so a net MMF (an inductor,
        a flyback, one winding driven with the others open) was returned
        entirely below the stack, and the loss depended on which way up
        the stack was listed. mmf_return_above() gives the share of the
        core's reluctance that lies above each layer - the joint (gap,
        bondline, lapped interface) at the mating plane of twin halves or
        under the plate of an E+I set, the ferrite spread along its path -
        and ac_resistance(mmf_return="core"), now the default, moves each
        layer's MMF by it. mmf_return="face" is the earlier rule.
        Balanced currents are unaffected.
        COPPER LOSS BY WAVEFORM. operating_point() treated the whole RMS
        of every winding as one sine at the switching frequency with the
        secondaries opposing the primaries. That put an inductor's DC
        through the AC resistance and gave a flyback an MMF cancellation
        it does not have. waveform = "auto" | "pulse" | "flyback" |
        "ripple" | "sine": the textbook waveform of each winding scaled to
        the RMS entered (ideal_winding_waveforms()), its exact Fourier
        series (waveform_spectrum()), the DC part on the DC resistance and
        each harmonic on the layer model at its own frequency and phase
        (copper_loss_waveforms()), up to 20 MHz. "auto" takes ripple for
        an inductor, pulses for an ungapped transformer, flyback for a
        gapped one; "sine" is the earlier treatment. acr_3d_factor
        multiplies the AC part only. New in the result: P_cu_dc_W,
        P_cu_ac_W, per winding I_dc, I_ac_rms, P_dc_W, P_ac_W, and
        waveform, net_dc_At, net_ac_rms_At, mmf_return.
        GAP-FRINGE LOSS IS NOT MODELLED, AND THE RESULT NOW SAYS SO. The
        field a gap throws sideways through the copper is outside a 1-D
        layer model; a field solve of a gapped ER23 inductor gave several
        times the AC resistance found here. For a gapped part with AC net
        ampere-turns the result sets gap_fringe_excluded while
        acr_3d_factor is 1, and gap_fringe_in_factor once a factor is
        entered. The AC loss is then a lower bound.
        CHECKS. B_ok is taken at the smallest core section
        (CoreDims.A_min_mm2, read from the catalog; B_peak_min_mT). The
        via barrels are checked in the operating point as well (via_ok per
        winding, from via_current_check(), via_dT_C). "checks" lists every
        check with its result. via_geometry_check() reports the smallest
        gap between a via land and copper it is not bonded to twice: to
        another winding (an isolation gap) and to another turn of its own
        winding, each against the copper spacing (via_other_*, via_same_*,
        copper_spacing_mm).
        CORE-LOSS BANDS. The Ferroxcube laws do not meet at their joins,
        and the band was picked with <= at both ends, so 3C95 at exactly
        150 or 300 kHz took the lower band. The vendor workbook gives a
        band its lower edge; ferroxcube_Pv_kW_m3() now does the same
        (lower <= f < upper, the top band keeps its upper edge, a
        frequency in the 1 Hz some bands leave between them is inside the
        table and sets between_bands). Within 10 % of a join, near_join
        holds what the other band gives at that point.
        A_L WITHOUT A GAP. The reluctance chain with no gap and no bondline
        is two halves mated with no interface at all: 1.5 to 2.2 times the
        catalog A_L on the listed sets. resolve_A_L_nH() holds the result
        at the catalog value of the set (mating="catalog", the default); a
        gap or bondline whose reluctance exceeds that joint takes over as
        before. mating="ideal" returns the chain, and the solver reference
        files use it, because the exported models have touching faces.
        FIRST RESONANCE. ltspice_model() gave 1/(2 pi sqrt(L C)) of the
        first winding alone. Leakage between the windings lowers the true
        value (7.8 % in the audit's widest case). f_res_Hz and
        f_res_grounded_Hz are now the lowest natural frequency of the
        whole inductor and capacitor network.
        CAPACITANCE BESIDE THE ADJACENT PLATES. stray_capacitances(): every
        copper layer to the core (the outer layers across the gap to the
        back plates, every layer by its edges to the post and the leg
        walls), and layers with one layer between them (through the slit
        of the layer between and around its edges). Given core=...,
        winding_capacitances(), winding_capacitance_network() and
        layer_capacitance_matrix() include them with the core floating;
        the Winding capacitance window, export_ltspice(strays=True) and
        the Q3D layer comparison do so by default. Two factors
        (CORE_EDGE_FACTOR, SKIP_EDGE_FACTOR) are set from Q3D layer solves
        of two ER23 boards, where barrier and self capacitance then agree
        with Q3D within 2 %. Without core the functions return the v7.9.0
        values. Sheets further apart, and any path to a grounded chassis,
        are still left out.
        CHANGED RESULTS against v7.9.0: inductance of an ungapped set
        (catalog A_L); operating-point copper loss; AC resistance with net
        ampere-turns; core loss exactly at a band join; capacitances where
        the core is given; first resonance. Balanced AC resistance, DC
        resistance, leakage of two and three windings, geometry, every
        CAD export and the Q3D and Maxwell model scripts are unchanged,
        and settings files load as before.
        NOT RUN for this release: AEDT, LTspice, KiCad, Allegro.
  v7.9.0 Q3D LAYER MATRIX: ONE NET PER COPPER LAYER, AND ITS REDUCTION.
        WHY: a field solver holds each net at one potential. With one net
        per winding its capacitance matrix gives the barrier capacitance
        and nothing about the voltage along a winding, so it cannot check
        the capacitors of the LTspice network. With one net per copper
        layer it gives the capacitance between every two layers, to the
        core and to ground, and those reduce to the terminal capacitors.
        export_q3d_script(layers_as_nets=True) writes that build: every
        copper layer is its own conductor, named like its turn
        (P1_t1_L02); each via barrel is cut between the layers it joins,
        by one dielectric thickness centred between the two copper faces,
        and each piece is united with its layer (via_barrel_spans());
        terminal pins join the layer they stand on; the core halves are a
        conductor (1e6 S/m), to be left floating; no sources or sinks; a
        capacitance-only setup. Beside the script it writes
        <name>_expected_layer_matrix.txt: this toolkit's estimate of the
        same matrix in the layout of a Q3D matrix export
        (layer_capacitance_matrix(), write_q3d_expected_layer_matrix()).
        The default export (one net per winding) is unchanged.
        read_capacitance_matrix() reads the matrix Q3D exports, or its
        table pasted under any title: tabs, commas or spaces; Maxwell or
        SPICE form; the unit from the file or an argument. A file that
        states none is read as pF (or F), or, where that is more than ten
        times off the toolkit's estimate, as the unit that fits; both
        cases are reported as such.
        reduce_layer_capacitance() turns a layer matrix into the matrix
        between the winding terminals, two ways. "C_pF": the voltage
        rising around each turn from the layer's slit, every capacitance
        spread evenly around the turn - the definition of
        winding_capacitance_network(), so the result compares with it
        value for value and can stand in for it. "C_mean_pF": every layer
        at its mean voltage, which is all the matrix itself supports. The
        two agree on every charge that passes between windings and differ
        in the energy held inside a winding. Core nets are removed by
        requiring that they carry no net charge (core="floating", the
        default) or taken as part of the reference (core="grounded");
        CHASSIS / GND nets are the reference. Also returned: each adjacent
        layer pair, the coupling between layers that are not neighbours,
        to the core and to the reference - the terms the toolkit's own
        estimate leaves out - and barrier, pair and self capacitance.
        reduce_q3d_layer_matrix() does the reading and the reduction and
        sets the result beside the toolkit's estimate;
        layer_capacitance_report() and render_q3d_layer_fig() present it.
        Reducing the toolkit's own layer matrix returns
        winding_capacitance_network() to rounding.
        LIMITS: the reduction still assumes the voltage rises evenly
        around each turn and that a layer's couplings are spread evenly
        around it; a slit, a via or a tab is in the layer capacitances but
        not in that profile. NOT RUN IN Q3D: the script was replayed
        against a stand-in for the AEDT editor (bodies, cuts, materials,
        setup), and the reader was checked on files laid out like
        published Q3D matrix exports and like the table exported in August
        2026 from a hand-built 13-net model of the platform part. Check
        the net count after AutoIdentifyNets before solving.
        Every other result and export is unchanged.
  v7.8.0 CAPACITOR NETWORK FOR THE LTSPICE EXPORT.
        winding_capacitance_network() returns the capacitance matrix
        between the winding terminals, from the field energy of the
        interfaces with EVERY winding carrying its own voltage: linear from
        IN to OUT, 1/N per turn and linear with azimuth from each layer's
        slit - the profile winding_capacitances() already uses for its one
        driven winding. The energy is a quadratic form in the 2n terminal
        voltages, and its matrix is the nodal matrix of a network with one
        capacitor between every two terminals (two windings: the
        six-capacitor model). The integral over a turn is exact: the
        potential difference is piecewise linear, so Simpson's rule on the
        two stretches beside the lower layer's slit has no error.
        ltspice_model() and export_ltspice() gain capacitance="network"
        (default) | "lumped". Network: C_<w> across each winding plus
        C_<a>i_<b>i, C_<a>i_<b>o, C_<a>o_<b>i and C_<a>o_<b>o between two
        windings that face each other; branches of value zero are left
        out. Lumped: the v7.7 circuit. Single network values can be
        negative (the one across a winding, in interleaved stacks); the
        network as a whole is positive semidefinite.
        WHY: the charge passing between windings depends on both winding
        voltages and on which ends are quiet. ER23, 5 T : 2 T x 3 sheets,
        per volt across the primary: 163 pC into the secondary with like
        ends quiet and 381 pC with unlike ends quiet; the lumped form gave
        327 or 0, and 545 or 218. First resonance with the secondary
        grounded at OUT: 1.17 MHz (lumped form: 757 kHz).
        Reduced the way winding_capacitances() measures, the network
        returns the same C_self, C_pairs and C_iso. winding_capacitances()
        itself, and every other result and export, are unchanged.
        TEST BENCH: the other windings now FLOAT. Each keeps its load
        across its terminals and reaches ground only through Rgnd_<w> =
        {RGND}, 1G by default; .param RGND=1u grounds every OUT terminal
        (v7.7 grounded them all). The bench and README.txt state the first
        resonance with the other windings open for both settings,
        f = 1/(2 pi sqrt(L11 x'Cx)): every winding at the voltage the
        inductance ratios give it (IN_k = L_k1/L_11, OUT_k = 0), and, when
        floating, each other winding shifted to the level that leaves it
        without net charge. ER23 platform part: 1.62 MHz floating,
        1.17 MHz grounded. A resonance beyond the sweep is marked as such.
        Grounded, the bench also reads the charge pushed into another
        winding per volt across the first, I(Rgnd_<w>)/(2*pi*freq) on the
        open trace: 163 pC for the platform part (lumped form: 327 pC). The
        notes give it with the band where it reads true, for each winding
        where it is not a small remainder of larger terms.
        BENCH NOTES, THREE OR MORE WINDINGS: with several windings shorted
        the inductance above the resistance plateau is not one value. The
        notes and README.txt now give both ends when they differ by more
        than 1 %: L_short_low_H while the shorted windings share the
        current by their resistances (first leakage leg plus the reflected
        legs of the others weighted by the squares of their shares), and
        L_short_H at the high end. v7.7 named L_short_H alone, which such a
        part reaches only well above the plateau. Two windings: unchanged.
        ALSO: a winding without capacitance in the model (one turn) no
        longer has notes that speak of C_<w> or of a resonance.
        ALSO: a capacitor of value zero is no longer drawn (v7.7 drew
        C = 0 across a single-layer one-turn winding).
        Same limits as winding_capacitances(): neighbouring plates only,
        uniform azimuthal density, NO capacitance to the core. Checked by
        reading the drawn schematics back and against a closed-form energy
        of two linear ramps. The v7.7 export has been run in LTspice; the
        negative capacitors of the network have NOT.
  v7.7.0 LTSPICE EXPORT. export_ltspice() writes a folder with the lumped
        equivalent circuit of the design: <name>.asc, the circuit drawn as
        a native LTspice schematic; <name>.asy, the part as a schematic
        symbol that uses that schematic as its circuit; <name>_tb.asc, a
        test bench; <name>.cir, the same network as a .subckt netlist; and
        README.txt. ltspice_model() returns the element values. Every value
        is one an analysis already reports: winding_dcr() for the
        resistance, coupling() for the inductance matrix and the leakage,
        winding_capacitances() for the self and pair capacitances.
        CIRCUIT. Each winding is IN - R_dc - Llk - L - OUT with
        L = turns^2 x A_L and all L coupled at K = 1. That is how coupling()
        builds its matrix, so it holds any number of windings. A stack whose
        leakage star has a negative leg (a winding sandwiched between two
        others) is written with self inductances and one K per pair
        instead; that form can also be asked for. C_self sits
        across each winding and each pair capacitance between the two IN
        terminals. The phase dot is the IN terminal.
        FIRST CUT BY DESIGN: no core loss, no AC resistance, no dielectric
        loss, no saturation. The capacitances are lumped at the terminals:
        they return the reported self, pair and barrier values but not how
        the charge between two windings divides along the turns.
        The files are ASCII with CRLF line ends. They were checked by
        reading the drawn schematics back with an independent reader and
        solving the network; they have NOT been opened in LTspice.
        No other calculation, export or settings file changes. New: imports
        os and textwrap; section 14.
  v7.6.1 COIL DRAWING FIX. render_axes() still called
        core_outline_mmc(core, r_corner=0), a v7.5 call, so the Coil screen
        and the CLI picture painted the ferrite legs with SHARP corners
        (leg-tip flat present, radii missing). Zoomed in, the sharp ferrite
        corners crossed the radiused cut-out although nothing touched: the
        fit check, the cut-out itself, the via check, the exploded view and
        the solver scripts already used the real radii (ER23: R0.8 ferrite
        in an R0.6 cut-out, 0.189 mm at the corner, 0.075 mm at the faces).
        Now the drawing paints core_outline_mmc(core), and the dotted plate
        envelope carries the outside corner radius (core_plate_outline_mmc).
        No calculated value, export or settings file changes. New tests read
        the painted artists back from the axes and measure them against the
        catalog numbers and the reported fit, for all 21 cores.
  v7.6.0 REAL CORE OUTLINE. The cores catalog now carries every plan-view
        dimension the datasheets list: the leg opening between the outer-leg
        tips (footprint.c - "C min" on ER sheets, "G min" on EQ sheets) and
        the corner radii (footprint.corner_radius), plus the makers'
        recommended PCB cut-out where one is printed and a `datasheet` block
        with every dimension as printed and its source. Values that could
        not be found are flagged "assumed" in the catalog.
        GEOMETRY. CoreDims gains c_nom / c_mmc / r_outer / r_tip /
        cutout_radius_rec. The ferrite leg is drawn with its tip cut back
        to a flat at c/2 and with radiused corners (core_leg_frame,
        core_outline_mmc) instead of a sharp leg whose arc ran to the long
        side. The board cut-out follows it: Margins.pcb2core_c sets the
        board neck inside the leg opening, and the eight right-angle
        corners take one radius, Margins.slot_radius_mm - None (default)
        = automatic: the datasheet's cut-out radius, else the core radius
        minus 0.2 mm, held at 0.25 mm (a 0.5 mm router bit) where the
        ferrite radius allows it (cutout_corner_radius). Frame keys slot_x_neck /
        slot_radius_tip / slot_junction_r extend the shared line/arc
        primitives; every export inherits the new contour.
        FIT CHECK. _core_fit samples the real MMC ferrite outline against
        the cut-out. A radiused ferrite corner inside a radiused cut-out
        corner is more open than the faces for any cut-out radius up to
        r_core + clearance, so the v7.4 "maintain fit" slot growth is no
        longer needed: Margins.slot_height_mode, Derived.
        slot_height_requested_mm and render_slot_axes() are REMOVED, and
        render_layer_check_fig no longer returns slot_detail.
        RESULTS THAT MOVE: the board-bearing arc of the via ring grows
        (ER23 with a 0.3 mm slit: 41.3-138.7 deg; v7.5 gave 48.0-132.0
        with an R0.5 corner in "maintain fit"), the cut-out height is the
        entered one (12.90 mm, was 14.30), and outer_legs_area_mm2 is the
        real outline's area (ER23: 51.73 mm2, was 54.70), which changes
        A_L only through the adhesive term. Margins.cu2cu defaults to
        0.3 mm with the new Margins.conformal_coated = True (0.6 uncoated).
        The 3D AC-factor reference geometry is pinned at its v7.5 slit, so
        acr_3d_factor_at() is unchanged. No other calculation changed.
        MAXWELL / Q3D / EDDY. Outer legs and plates are swept polyline
        profiles of the nominal outline (same idiom as the cut-out tools)
        instead of boxes with the window cylinder subtracted.
  v7.5.0 Desktop presentation visuals (planar_magnetics_visuals.py and the
        Studio). NO ENGINE CALCULATION CHANGED: every result dictionary and
        every export is identical to v7.4.2. The only code edit in this file
        is in render_stack3d_axes(), which now adds its collections with
        autolim=False so it no longer raises "Axis limits cannot be NaN or
        Inf" on matplotlib 3.11 (limits were already set explicitly).
  v7.4.2 Desktop update for dropdown readability and notebook tab focus.
  v7.4.1 Operating-point reports distinguish volt-second swing from the
        on-pulse peak. A signed starting flux anchors the latter for gapped
        transformers and inductors. Updated desktop identification and guides.
  v7.4.0 Finished radii on outer-leg PCB slots with independent copper and
        maximum-material core fit checks. CAD outputs use the routed profile.
  v7.3.0 Audited engineering and export calculations, catalog and settings
      validation, and a revised four-stage desktop UI. The CLI shares the
      same default design margins as the desktop app.
  v7.2.0 CHIRALITY (WINDING SENSE) OPTION - "CW" | "CCW".
      WindingPlan.chirality, default "CW" = every prior design
      (byte-identical outputs, verified). "CCW" is the IN-PLANE y-axis
      mirror of the CW artwork applied PER LAYER: x -> -x on each
      layer's final geometry, with the top-to-bottom layer assignment,
      turn map and z-positions untouched (current still enters L1).
      Because the canonical outline is y-symmetric, this reduces
      exactly to:
        (a) computed region axes mirrored A -> 180 - A (an explicit
            Winding.axis_deg override is honored verbatim, unmirrored:
            you asked for that angle, you get it), and
        (b) a chirality sign s (= plan.chi_sign, +1 CW / -1 CCW) on
            every theta_v offset:
              via k  (k = 0..n):  axis + s*(2k - n) * theta_v
              turn j (j = 1..n):  rot = axis - 90 + s*(2j - 1 - n) * theta_v
      Inductor example (axis 270): CW in-pad lands SW of the pole and
      the out-pad SE; CCW swaps them - the mirrored twin for
      anti-aligned-moment paralleled pairs (first-order stray-field
      cancellation; the 2SF output-inductor pair is the motivating
      part). DCR / ACR / MMF / capacitance / leakage / core loss are
      chirality-invariant (mirror isometry) - asserted by the v7.2
      audit. All artwork exports inherit chirality through
      placements/vias; every export header now stamps the winding
      sense (DXF 999 comment, KiCad title_block, Allegro header,
      Maxwell header - Q3D and Eddy transform the Maxwell source, so
      they inherit the stamp). via_geometry_check applies the same
      sign and its cache key includes chirality. Capacitance
      rasterization is chirality-canonicalized (masks evaluated at
      chi_sign*rot, the CW-equivalent geometry): overlap areas are
      exact mirror invariants, so a CCW twin reports bit-identical C
      to its CW part instead of raster-quantization-shifted values.
  v7.1.4 Capacitance report: per-interface bars now annotated with the
      numeric C (pF); tick labels carry turn numbers (T#-T#, so
      equal-turn zero-voltage interfaces are identifiable) and the
      true separation when it differs from the stack dielectric
      (blank-widened interfaces). Previously only bar heights showed.
  v7.1.3 Single-winding L report: the mu_i tolerance band is now
      propagated THROUGH the reluctance chain for gapped designs (raw
      +/-20% on a 96%-gap-dominated 0.24 mm design is really ~+/-1%
      on L); a gap-sensitivity line (+/-10 um) is printed alongside,
      since the grind tolerance is the actual dominant term. Ungapped
      designs keep the raw band (chain reduces to it at g=0).
  v7.1.2 BUGFIX: the Maxwell/eddy shared geometry builder and the Q3D
      export sized the PCB dielectric block from plan.total_layers,
      which excludes v7.0 blank layers - with 2 blanks the board was
      0.394 mm short and the top copper layers sat outside it. Both
      z_top computations now use len(stack.layer_windings) (utilized
      count), matching assemble_stack3d. Cosmetic: layer-check title
      and Q3D header now report utilized (winding) counts.
  v7.1.1 cu2cu 0.3 -> 0.6: IPC-2221 Table 6-1 uncoated external
      conductor spacing for the 31-50 V band (35 V bus), removing the
      conformal-coating dependency that 0.3 required. Verified cost:
      +0.08 mohm on the ER23 3Tx3p choke at 100 C (3.18 -> 3.26).
  v7.1 PLATFORM MARGIN DEFAULTS (design decision, 2026-08-11).
      pcb2core_bd/din/dout/a: 0.20/0.15/0.20/0.20 -> 0.15 all (diametral,
      against the MMC core - verified: derive() consumes the CoreDims
      MMC properties). cu2pcb_in 0.375 -> 0.3, cu2pcb_out 0.5 -> 0.3,
      cu2cu 0.5 -> 0.3. Rationale: MMC basis makes pcb2core floors
      tails-multiplied; cu2pcb stays above the IPC-2221 0.25 mm routed-
      edge working minimum; cu2cu stays ~2.4x the 2 oz etch floor.
      REQUIRES fab-drawing note: internal routed cutouts <= +/-0.1 mm.
      Net on ER23: track width 4.75 -> 5.075 mm. Saved settings files
      carry margins explicitly and are unaffected.
  v7.0 BLANK LAYERS + EXPLICIT TURN ASSIGNMENT + INDUCTOR REPORTS.
      - BLANK_LAYER ("-") entries in Stackup.layer_windings: utilized
        layer count may exceed the winding layer count (bounded by the
        core-window budget as before). A blank keeps its copper
        thickness in z (fixed platform stackup) but emits no coil, no
        MMF step, no ACR layer, no capacitance electrode, and no
        artwork in any export (all copper flows from placements).
      - Stackup.layer_turns: optional explicit turn per layer in ANY
        order (e.g. 2Tx2p palindrome 1,2,2,1). Parallel-branch index is
        bookkeeping; validation requires each turn exactly `parallel`
        times. None -> legacy k//p+1 occurrence rule, so every existing
        settings file and script keeps its exact behavior.
      - interface_capacitances(): per-interface separation now computed
        from the layer indices, honouring blanks (n blanks between two
        coils -> s = (n+1)*diel + n*cu); Palmer factor per interface.
        Bit-identical to v6.x when no blanks. New s_mm key.
      - Inductor (single-winding) reports: coupling() accepts one
        winding (1x1 L = N^2*A_L(g,t), k=1); render_coupling_fig shows
        L with the mu_i/A_L tolerance band and the L-vs-gap curve;
        render_cap_fig reports intra-winding self-C with C_iso marked
        n/a instead of dividing by zero in R_p_iso.
      - GUI: "Utilized layers" spinbox (grow/shrink with trailing
        blanks), "-" choice per layer, per-layer TURN spinbox with live
        parallel-branch grouping and validation; settings JSON gains
        layers-with-blanks + layer_turns (older files load unchanged).
  v6.15 SHOW PCB on Screen 1: render_axes(show_pcb=) overlays the PCB
      outline (Edge.Cuts square from via_ring_r + r_cap + pcb_margin,
      centre hole at din_pcb, both leg-slot cutouts) in light green,
      plus cu2pcb_in/out and pcb2core_bd/din margin callouts under the
      Dimension callouts toggle. New "Show PCB" checkbox on Screen 1,
      default ON, persisted in settings JSON (older files load with
      the default). CLI draw path unchanged (show_pcb=False default).
  v6.14 COMPLETE FERRITE MATERIAL DEFINITION IN THE FEA EXPORTS.
      - The emitted ferrite AddMaterial now carries all five core
        properties: permeability, conductivity, mass density, and
        saturation flux density (the 100 C value preferred as the
        conservative limit, 25 C fallback), alongside the Power-Ferrite
        core-loss coefficients added by the loss block. Previously
        density lived only on the loss EditMaterial and saturation was
        never emitted. A missing JSON density is called out in a script
        comment rather than silently omitted.
      - Saturation is emitted as a material attribute (saturation_mag,
        Tesla). The magnetostatic and eddy solves here are LINEAR-mu, so
        it is carried for reference and for nonlinear setups, not
        enforced - a BH curve is still required for a saturating run.
  v6.13 FIX: core-loss EditMaterial was wiping mu_r and sigma.
      - The v6.12 JSON-material core-loss block emitted an EditMaterial
        that set only the loss properties. AEDT's EditMaterial REPLACES
        the property set, so the omitted permeability and conductivity
        reverted to their defaults (mu_r -> 1, sigma -> 0) - the ferrite
        effectively vanished from the eddy solve (reported: 3C95
        exported with mu_r = 1). The block now RE-STATES permeability
        and conductivity (recomputed locally, since they are otherwise
        local to the magnetostatic builder) so only core loss is added.
      - Verified: 3C95 -> 3000, N97 -> 2300, 3F36 -> 1600 in every
        emitted FERRITE permeability statement; none revert to 1.
  v6.12 EDDY EXPORT NOW EMITS CORE LOSS FOR JSON MATERIALS.
      - BUG (found on 3C95): export_maxwell_eddy_script() only wrote
        Power-Ferrite coefficients for ACT materials in the in-code
        MATERIAL_LIBRARY. A JSON-library material reached the solver
        with NO loss model at all - no cm/x/y, nothing. A new branch
        emits Power Ferrite from the JSON material: Ferroxcube-piecewise
        materials contribute the band covering the solve frequency with
        the temperature factor folded into cm (Maxwell has no T term),
        modeled cm/x/y are emitted verbatim, and anything else is
        reconstructed from steinmetz_fit()'s anchor. An out-of-range
        frequency/temperature prints a WARNING in the script.
      - The ACT (frequency-dependent mu_e) path is now gated on the mat
        actually being ACT-shaped (loss_pts_100C present), so a JSON
        material whose grade NAME collides with an ACT grade (3F36) no
        longer crashes into the ACT branch - it takes the JSON branch.
      - export_maxwell_eddy_script() gains temp_C (default 25.0) for
        the temperature factor above; the GUI passes the solution
        temperature through.
  v6.11 SOLUTION TEMPERATURE.
      - export_q3d_script() gains temp_C (default 20.0, the previous
        hard-coded value) and passes it to
        write_q3d_expected_matrices(), so the expected R/L/C targets are
        stated at the temperature actually being solved.
      - GUI (studio v6.11): "Solution temperature (C)" sits directly
        under the default analysis frequency on the layer-stackup
        screen, default 25 C, validated -75..250 C, saved as
        stack.default_temp_C. It pre-fills the DC-resistance,
        AC-resistance and operating-point windows and the Q3D export
        dialog, each of which keeps its own field.
      - NOTE the two behaviour changes this default carries: the DCR /
        ACR windows previously pre-filled 20 C (now 25), and the
        operating-point window previously pre-filled 100 C (now 25).
        The latter is NOT cosmetic - operating_point() picks the
        saturation limit at 100 C when temp >= 60 C and at 25 C below
        that (410 vs 510 mT on N97), and with v6.10's Ferroxcube model
        core loss is now temperature-dependent too. Set the
        operating-point field back to the real hot-spot temperature
        before reading a saturation verdict.
  v6.10 FERROXCUBE PIECEWISE CORE-LOSS MODEL.
      - ferroxcube_Pv_kW_m3() implements the vendor workbook form
            Pv[W/m3] = Cm*f^x*B^y*(Ct2*T^2 - Ct1*T + Ct)
        f in Hz, B in TESLA, T in degrees C (workbook tabulates mW/cm3
        = kW/m3, i.e. the above / 1000). Coefficients are BANDED in
        frequency and discontinuous across the joins, so the band is
        selected from the operating frequency; outside the tabulated
        span the nearest band is used and out_of_range is set. A
        separate T_valid_C window (the workbook's 20-120 C sweep) sets
        T_out_of_range - relevant because cold-start extrapolation is
        not vendor-backed.
      - steinmetz_fit(mat, f_hz, T_C) routes materials whose core_loss
        model is "ferroxcube_piecewise" through the band lookup and
        returns alpha=x, beta=y anchored AT the operating frequency, so
        the existing Pv_ref*(f/f_ref)^alpha*(B/B_ref)^beta consumer
        reconstructs the vendor expression exactly. core_loss_W() gains
        T_C and passes the operating-point temperature through.
        Legacy paths (loss_reference_points, loss_pts_100C, ACT
        coefficients) are untouched.
      - VALIDATION: reproduces the workbook's own computed cells to
        1e-6 relative, and lands within +5% / +1.3% of the 3C95
        material datasheet at 100 kHz/200 mT for 100 C and 25 C.
  v6.9 E+I ORIENTATION FLIP, PCB WINDOW PLACEMENT, DEFAULT FREQUENCY,
       UNIFIED EXPORT DIALOGS.
      - E+I assemblies now build ER HALF ON THE BOTTOM, I PLATE ON TOP
        (was inverted in v6.8). The pole recess for a ground gap sits
        at the pole TIP facing the I plate; the bondline still shifts
        the upper piece (+t), so legs = t and center = g + t exactly
        as before. E+E twins unchanged (centered output byte-identical
        to v6.8 non-comment).
      - export_maxwell_script / export_q3d_script /
        export_maxwell_eddy_script take pcb_bottom_clearance_mm
        (None = centered, the historical behavior): the distance from
        the NOMINAL window floor to the bottom copper layer. The GUI
        offers Centered / Bottom (= exactly cu2core_z, away from the
        gap plane at the top joint) / Specify, validating a specified
        value against cu2core_z on BOTH sides at the MMC window while
        the FEA geometry itself remains NOMINAL throughout - as it
        always has been (only fit/budget checks use MMC).
      - GUI (studio v6.9): PCB placement + default analysis frequency
        live on the layer-stackup screen; the frequency pre-fills the
        ACR/capacitance/operating-point windows and every export, each
        of which keeps its own editable field. All parameterized
        exports (Maxwell, Q3D, Eddy) gather EVERY input in one dialog
        (sweep bounds, drive, decimation, margins, ...) before the
        file picker. Settings files carry pcb_placement and
        default_f_khz; older files load with centered/350 defaults.
  v6.8 JSON LIBRARIES, ADHESIVE BONDLINE, ASSEMBLY-AWARE A_L & FEA.
      - Core and material libraries are external JSON files
        (planar_magnetics_cores.json / planar_magnetics_materials.json)
        loaded at GUI startup; load_core_library() /
        load_material_library() / core_from_json() / mat_adapter() /
        material_models_for() are the API. The material dropdown shows
        only the MODELS whose base grade the vendor offers for the
        selected core set. Material models are named <grade>_<model>
        (N97_simple now; _BH / _u_vs_f dataset slots reserved).
      - CoreDims carries explicit MMC overrides (JSON stores nom + mmc,
        never re-derived from tolerances), assembly_type (E+E or E+I),
        the I-plate thickness, and the two mating-face areas. Stack
        budget is assembly-aware: window_total = wound_halves x recess.
      - ADHESIVE BONDLINE t_adh (um, GUI Screen 1): one glue joint per
        assembly, so the legs see t and the recessed center post sees
        g + t. assembly_A_L_nH() is the reluctance chain
            A_L = mu0/( l_e/(mu_i A_e) + (g+t)/A_post + t/A_legs )
        and resolve_A_L_nH() routes every A_L consumer: JSON materials
        (A_L_model == "mu_i_chain") through the chain, legacy
        CORE_MATERIALS dicts through the untouched catalog-A_L path.
        t = 0 is PERFECT MATING and sits above catalog A_L on purpose:
        the catalog value back-solves to the equivalent lapped
        interface (2.75 um for Ferroxcube ER23 3F35; 3.6 um lands the
        EIR23 N97 catalog 3400 nH), which is the FEA-vs-hardware L_m
        gap made into an input. The coupling window reports computed
        A_L, catalog A_L, and that equivalent interface side by side.
      - Maxwell geometry is assembly- and bondline-aware: E+I builds an
        I plate below the ER half (single window, single pole recessed
        by the full g); t_adh shifts the top piece so the FEA gaps are
        exactly the analytic ones. With a chain material the FEA
        ferrite is mu_i (the interface is now PHYSICAL in the model) -
        replacing the old mu_e-with-perfect-mating convention, which
        remains for legacy materials. Q3D and eddy exports inherit all
        of it; expected-matrices reports state A_L(g,t).
      - steinmetz_fit() accepts JSON materials: verbatim Cm/x/y when
        core_loss.modeled, else a fit from loss_reference_points
        (alpha from a same-B pair, beta from a same-f pair, assumed
        values where the datasheet grid does not provide one), else the
        legacy loss_pts_100C; refuses, naming the model, when nothing
        is available. N97 datasheet points give alpha 1.368 (beta
        assumed 2.5 - no same-frequency pair in that Pv table).
      - REGRESSION: legacy exports (built-in core + CORE_MATERIALS)
        are non-comment byte-identical to v6.7 including a 0.05 mm
        gapped magnetostatic build; comment prose reworded only.
  v6.7 SELF-CAPACITANCE: EXACT ALONG-TURN POTENTIAL PROFILE.
      Audit finding (verified against a closed-form N-layer inductor,
      a direct linear solve of the floating-conductor network including
      coupled floaters, charge neutrality to 1e-14, and er scaling):
      the self-C implementation was exact for its stated model, but the
      model's "mean potential per layer" assumption strictly
      UNDERESTIMATES - a driven layer ramps +/-1/(2N) about its mean,
      and against an equipotential floater the dropped term is exactly
      C/(12 N^2) per interface, pure added energy. The energy sum now
      uses exact second moments:
        driven vs floater : (vmean-u)^2 + 1/(12 N^2)
        driven vs driven  : ((ta-tb)/N)^2 + g(1-g)/N^2  (g = slit
                            rotation offset / 360)
        floater vs floater: (ua-ub)^2
      Floating potentials depend only on the means: unchanged. C_iso,
      C_pairs, interface caps: unchanged. Validated against an
      independent 3600-point azimuthal integration (agreement to the
      discretization floor). On the id_aux_flyback design (6T:3T:3T,
      12 layers): P1 27.27 -> 28.04 pF (+2.8%), S1/S2 22.42 -> 25.22 pF
      (+12.5%). On a 2T secondary the old model was -33% low; the
      correction dies off ~1/N^2 and is sub-percent only for N >~ 10.
      A 3T winding's MIDDLE turn sits exactly at the floater potential,
      so its interface energy is ENTIRELY the previously-dropped term.
  v6.6 GUI SETTINGS PERSISTENCE + DRAWING CALLOUT CLEANUP:
      - render_axes() callouts no longer cross: the slit (= cu2cu)
        label is centred ON the y-axis with a straight vertical leader,
        and the pole-diameter MMC label sits centred on the -y axis at
        the same row height as the r_in_win / r_out_win callouts (its
        old diagonal leader crossed the r_in_win arrow). The via-cap
        label was pulled inside the frame (was clipped at 1.04*lim).
      - GUI (studio v6.6): full design-settings save/load as JSON -
        see the studio header. Engine is unchanged beyond the callouts;
        all numerics identical to v6.5.
  NOTE ON NUMBERING: v6.4 and v6.4.1 were working builds inside one
  session and are SUPERSEDED - do not cite them. v6.4 shipped a
  jumper-axis short (below) that made every two-secondary Maxwell model
  wrong; v6.5 is the first clean multi-secondary reference point and
  the two modules are stamped together.

  v6.5 MULTI-SECONDARY SUPPORT (up to 2 secondaries; N-winding
  analysis; the jumper-axis fix folded in).

      [A] JUMPER AXIS - the bug that gated this release.
      export_maxwell_script() carried a hard-coded
      {primary: 270, secondary: 90} for the loop-closure jumper arc and
      the terminal excitation sheet. With two secondaries BOTH arcs were
      therefore built about 90 deg and each spanned 70.35-109.65 deg -
      bridging S1_out (81.42) to S2_in (98.58), shorting the two outputs
      together while leaving S1_in and S2_out unclosed. Both now take
      the winding's own resolved axis from assemble_stack3d(), giving
      JMP_S1 47.19-86.50 and JMP_S2 93.50-132.81 deg with a 7.01 deg
      (1.23 mm) air gap between the strips. The terminal sheet is still
      built in the YZ plane and is now swung onto its axis with an
      oEditor.Rotate about Z, emitted ONLY when the angle is nonzero -
      so 90/270 designs produce identical script text and the validated
      +X reference direction is untouched (rotations are always < 90
      deg, so equal phase still means ampere-turn CANCELLATION).
      Caught by inspection, not by a check: jumper geometry is emitted
      as script text and never round-trips through via_geometry_check().

      [B] GEOMETRY.
      - Region axes are now per winding and computed, not hard-coded.
        Each ROLE owns a 180 deg half of the via ring (primaries the
        bottom, centred 270; secondaries the top, centred 90); with k
        windings in a role that half splits into k equal sectors and
        each winding takes its bisector:
            k=1 -> 90 / 270      (identical to v6.3)
            k=2 -> 45 and 135    (secondaries), 225 and 315 (primaries)
        Winding.axis_deg overrides any computed axis.
      - LEG-SLOT GATE (and it BITES on the 45/135 split): the via
        ring lies outside the dout_pcb tongue, so a via pad is only on
        board where |y| > bd_pcb/2. For ER23/3.6/13 at via_area 2.3 the
        usable top arc is 43.69 - 136.31 deg (92.63 deg), so the 45 deg
        line sits 1.3 deg inside the edge and CANNOT host a chain: a 2T
        secondary centred there hangs 19 deg of via pad over the core
        leg cutout. WindingPlan.axis_mode selects the response:
            "fit"   (default) - divide the SLOT-FREE ARC into k equal
                    sectors and take each bisector: the line from the
                    origin through the midpoint of that winding's
                    allocated arc. For ER23/3.6/13 the top arc is
                    43.69-136.31 deg, so two secondaries get 46.31 deg
                    sectors and axes at 66.84 / 113.16 deg. At k=1 the
                    bisector IS the role centre, so single-secondary
                    designs are unchanged from v6.3 (90 / 270).
            "split" - use the literal 180 deg bisectors (45 / 135) and
                    RAISE, naming the overhang, if they do not fit.
        slot_free_arc() and suggest_region_axes() expose the solver.
      - assemble_stack3d() no longer refuses >1 secondary/primary. New
        gates: per-pad leg-slot margin, inter-winding pad clearance
        (chord - 2*r_cap >= cu2cu), and an EXACT foreign-via-to-copper
        polygon check (via_geometry_check(), memoised) run up front
        instead of only inside the layer-check figure.
      [C] ANALYSIS.
      - coupling() returns the full NxN L and k
        matrices. Self-leakages come from the pairwise MMF energy
        integrals through the standard STAR (T-model) solve:
            L_lk,ij / Ni^2 = x_i + x_j,   l_i = Ni^2 * x_i
        exactly determined at N=3, least-squares above, and reduced to
        the v6.3 half/half convention at N=2 so two-winding numbers are
        bit-identical. A negative star leg is reported, not hidden - it
        is the normal signature of a sandwiched winding.
        ac_open_r_matrix(), decompose_q3d_acr() (balance vector from
        default_winding_currents) and write_q3d_expected_matrices() are
        NxN. Maxwell eddy export emits one winding group per winding
        ("pri", "sec" at k=1, "sec1"/"sec2" at k=2), an NxN AssignMatrix
        and NxN R/L/CplCoef report tables; the voltage-drive circuit
        prediction reflects each secondary load in parallel.
      - winding_capacitances() adds C_pairs_pF per winding pair, and
        C_iso_pF now means the ISOLATION-BARRIER term (role-crossing
        pairs only) so a secondary-to-secondary cap is not folded into
        the barrier number. Unchanged at one secondary.
      - KiCad polarity dots now mark every winding START (v.kind=="in"),
        not the hard-coded pins 1 and 7.

      [D] REGRESSION, single-secondary 5T/2Tx3p reference design:
      KiCad, DXF, Q3D and Maxwell magnetostatic exports are BYTE-
      IDENTICAL to v6.3. The eddy script differs only in prose, an added
      region-axis header, and row-major report-table cell ordering; all
      numerics unchanged (I_pri 4.382 A pk, I_sec 10.945 A pk, I_mag
      0.188 A pk, P1 163.0 / S1 162.5 / total 325.4 mW, balanced
      24.9146 mohm, L_lk 5.7 nH, k 0.999961). coupling() and
      ac_open_r_matrix() return bit-identical values.

      [E] KNOWN OPEN ITEM: the 11-layer palindrome cannot host two
      symmetric secondaries (5 + 2a + 2b = 11 forces a+b = 3). The
      allocation used in testing was S1 = 2T x 2p, S2 = 2T x 1p, which
      is deliberately lopsided and is the reason the S1/S2 pair
      leakages differ (9.83 vs 14.66 nH). Symmetric outputs need 13
      layers or a shorter primary. NOT a code limitation.
  v6.3 FABRICATION EXPORTS (KiCad-centred release):
      - export_kicad(): full .kicad_pcb board - 11 net-tied filled
        zones on the true copper layers (In10.Cu declared unused for
        KiCad's even-count rule), every plated barrel a real via,
        Edge.Cuts square + pole hole + leg slots, physical stackup,
        SOLID zone-via connection (thermal spokes shed DRC crumbs at
        the 18 um pad/dome crescent), silkscreen pins 1-9 screen-
        clockwise from P-in with polarity dots at the winding starts
        (1, 7), silk ring inside the pcb_margin band.
      - export_kicad_testboard(): characterization build at
        pcb_margin 3.0 (30.4 mm sq) adding four probe spurs on F+B
        copper at pins 1/6/7/9, each a 2.2 mm continuation of the
        terminal cap ending in a net-tied 1.5 mm drill / 2.3 mm pad
        PTH: slide-in probes for AC work, soldered pin + Kelvin
        clips for the mOhm DCR reads. Flight artwork unchanged.
      - export_allegro_skill(): Allegro X 24.1 build script. Copper
        shapes + vias field-proven; the four boundary calls never
        found a working axlDBCreateLine signature - header carries
        an honest STATUS and the interactive fallback with exact
        coordinates. GUI button disabled pending that work.
      - Deterministic export UUIDs (hashlib, not process-salted
        hash()): boards regenerate byte-identically across sessions.
      - via_current_check(): IPC-2221 chart rating per barrel at
        dT 10 C, embedded in the eddy script targets.
      - 4-via "+" clusters at via_area 2.3 (0.5 mm webs on both
        diagonal and opposite pairs) shared by every exporter.
      NOTE: a KiCad "seam weld" was tried and REVERTED - it flattened
      a designed taper into a 0.13 mm notch and did not cure the
      zone-closure fill slivers (those are documented DRC exclusions,
      um^2-scale and non-functional). Outline geometry goes to every
      exporter untouched and byte-shared with the FEA models.
  v6.2 CORRECTED WINDOW SEMANTICS (user-verified vs Ferroxcube dim F
  v6.2 CORRECTED WINDOW SEMANTICS (user-verified vs Ferroxcube dim F
      and the TDK EIR twin): window = 1.6/half (3.2 set, 3.0 MMC),
      plate DERIVED = 2.0; stack budget includes +10% PCB height
      tolerance; dielectric default 5 mil (0.127 mm) with a mil/mm
      unit selector in the GUI. True layer gate: 12 @ 5 mil, 9 @ 0.2.
  v6  REAL PLATED VIAS: each via site is a cluster of vias_per_site
      drilled barrels (via_drill_mm, via_plating_um wall) emitted as
      tubes in all 3D exports and modeled exactly in the DCR/ACR
      chain; cluster-fit gate in derive(); via_area_dia default 2.0.
      Also fixes acr_3d_factor_at cross-design transfer (ratios, not
      absolutes - the old form inflated ~4x on low-R windings).
  v5  Maxwell eddy export defaults to VOLTAGE drive (V_in / I_load with
      parametric R_load) - the operating-point excitation; the
      current-driven variant remains available via drive="current".
      Frequency-dependent permeability + Power Ferrite core loss from
      the ACT material library; core loss enabled in the eddy solve.
  v4  Single full-pin-width jumper arc on the via ring; winding groups
      with coil terminals (matrix AND solid loss in one design);
      recorded field plots scoped to windings / cores.
  v3  FEA-calibrated 3D ACR factor; Q3D open-net matrix + decomposition.
  v2  Parallel layers, slot-clearance gate, operating point.
  v1  Geometry, DCR/ACR/capacitance/coupling, Maxwell + Q3D export.

================================================================================
 PLANAR MAGNETICS TOOLKIT - single-turn-per-layer winding standard
================================================================================
Standard construction procedure for a one-turn planar transformer winding
(one turn per PCB layer), per the design sheets for ER-type planar cores.

Construction steps (mirrors the Mathcad procedure):
  1. Core worst-case dims  -> PCB cutout dims via pcb2core margins.
  2. PCB cutout dims       -> winding window radii:
        r_in_win  = din_pcb/2  + cu2pcb_in     (inner copper radius)
        r_out_win = dout_pcb/2 - cu2pcb_out    (outer copper radius)
        r_bd_win  = bd_pcb/2                   (center-leg keep-out, reference)
  3. Draw circle r_in_win, draw circle r_out_win, fill between -> annular ring.
  4. Cut the ring with the slit rectangle
        x in [-cu2cu/2, +cu2cu/2], y in [0, y_tab_top]   -> "C" shape.
     y_tab_top = r_out_win + cu2cu + via_area_dia
  5. Union the two via-landing tab rectangles flanking the slit:
        x in [+cu2cu/2, +cu2cu/2 + via_area_dia], y in [r_in_win, y_tab_top]
        x in [-cu2cu/2 - via_area_dia, -cu2cu/2], y in [r_in_win, y_tab_top]
  6. Replace each flat tab top with a semicircular cap, radius via_area_dia/2,
     concentric with the via landing zone (overall height unchanged).
  7. Round all four rectangle-to-ring junctions with the same radius:
       - concave fillets where tab outer edges meet the r_out_win circle
       - convex rounds where the slit walls meet the r_in_win circle

All boolean operations are resolved analytically (exact line/circle tangency),
so the winding boundary is one closed contour of tangent lines and circular arcs.

Units: mm. Coordinate origin = core center-leg axis. Slit points +y.

Usage:
    python planar_magnetics_toolkit.py                # ER23/3.6/13 defaults
    python planar_magnetics_toolkit.py --cu2cu 0.4 --via-area-dia 2.5
    python planar_magnetics_toolkit.py --csv          # also dump outline CSV
================================================================================
"""

__version__ = "7.35.0"

from dataclasses import astuple, dataclass, field
from functools import lru_cache
import argparse
import os
import re
import sys
import textwrap
import numpy as np
import matplotlib.pyplot as plt


# ------------------------------------------------------------------------------
# 1. INPUT PARAMETERS
# ------------------------------------------------------------------------------

@dataclass
class CoreDims:
    """Core mechanical dimensions, nominal + tolerance (mm), from datasheet.

    Worst-case values for PCB fit are derived automatically:
      protrusions through the PCB (bd, a, din) -> nominal + tol  (largest core)
      winding window (dout)                    -> nominal - tol  (smallest window)
    """
    bd_nom:   float = 12.5    # core depth (B dim); sets PCB slot height for outer legs
    bd_tol:   float = 0.25
    din_nom:  float = 8.0     # center pole diameter (inner dia of winding window)
    din_tol:  float = 0.2
    dout_nom: float = 20.2    # winding window diameter
    dout_tol: float = 0.4
    a_nom:    float = 23.2    # overall core width
    a_tol:    float = 0.45
    # effective magnetic parameters (Ferroxcube ER23/3.6/13 datasheet)
    A_e_mm2: float = 50.2
    l_e_mm:  float = 26.6
    V_e_mm3: float = 1340.0
    # v7.9.1: smallest cross-section of the magnetic path (datasheet A_min).
    # The flux check uses it: the same flux is denser there than in A_e.
    # None = not listed, and the check falls back to A_e.
    A_min_mm2: float = 50.0
    # vertical (z) dimensions of ONE core half, from the datasheet side view
    half_h_nom: float = 3.6   # total height of one half
    half_h_tol: float = 0.1
    # v6.2 CORRECTED SEMANTICS (user-verified against the Ferroxcube
    # datasheet + the TDK EIR 23/5/13 twin): the datasheet dimension
    # F = 1.6 +/- 0.1 is the WINDOW (recess) depth of one half, NOT
    # the plate. The plate is DERIVED: half_h - window = 2.0 mm
    # (matching TDK's 2.0/2.1 plates and the shared C1 = 0.530/mm).
    # Set window: 3.2 nominal / 3.0 MMC - identical on both vendors.
    window_nom: float = 1.6   # recess depth of one half (dim F)
    window_tol: float = 0.1
    # ---- v6.8 assembly / JSON-library fields ----
    name: str = "ER23/3.6/13"
    assembly_type: str = "ER+ER"    # "ER+ER"|"ER+I"|"EQ+EQ"|"EQ+I"
    # wound halves: 2 recessed halves (E+E) or 1 half + flat plate (E+I)
    plate_h_nom: float = None       # I-plate thickness (E+I only)
    plate_h_min: float = None
    # mating face areas for the gap/adhesive reluctance chain
    center_post_area_mm2: float = 50.27
    outer_legs_area_mm2: float = 51.73   # v7.6: area of the real leg outline
                                         # (54.70 while the legs were sharp)
    # explicit MMC overrides (set by the JSON loader; None -> derive
    # from nom +/- tol exactly as before, keeping legacy behavior)
    bd_mmc: float = None
    din_mmc: float = None
    dout_mmc: float = None
    a_mmc: float = None
    window_mmc: float = None
    # ---- v7.6 plan-view leg detail, from the datasheet drawing ----
    # c: opening between the two outer-leg tips ("C min" on ER sheets,
    # "G min" on EQ sheets). The legs do not follow the window arc out to
    # the long sides: each tip is cut back to a flat at x = c/2. None = no
    # flat is dimensioned and the arc runs to the leg edge. A "min" spec
    # has no separate nominal, so c_nom = c_mmc = that minimum.
    # r_outer / r_tip: radii of the four outside corners and of the four
    # leg-tip corners of one half (ER23: R0.8, 8x).
    # cutout_radius_rec: the maker's recommended PCB cut-out corner radius
    # (ER23: R0.6 max), None when the sheet gives no cut-out drawing.
    c_nom: float = 17.5
    c_mmc: float = None
    r_outer: float = 0.8
    r_tip: float = 0.8
    cutout_radius_rec: float = 0.6
    geometry_basis: str = "datasheet"   # "datasheet" | "same shape, other maker" | "assumed"
    manufacturer: str = "Ferroxcube"

    @property
    def c(self):
        """Leg opening at MMC (smallest opening = most ferrite), or None."""
        if self.c_nom is None:
            return None
        return self.c_mmc if self.c_mmc is not None else self.c_nom                # 17.5
    @property
    def bd(self) -> float:
        return self.bd_mmc if self.bd_mmc is not None else \
            self.bd_nom + self.bd_tol                              # 12.75
    @property
    def din(self) -> float:
        return self.din_mmc if self.din_mmc is not None else \
            self.din_nom + self.din_tol                            # 8.2
    @property
    def dout(self) -> float:
        return self.dout_mmc if self.dout_mmc is not None else \
            self.dout_nom - self.dout_tol                          # 19.8
    @property
    def a(self) -> float:
        return self.a_mmc if self.a_mmc is not None else \
            self.a_nom + self.a_tol                                # 23.65
    @property
    def wound_halves(self) -> int:
        """Recessed (winding-carrying) halves in the assembly: 2 for
        E+E twins, 1 for E+I (the flat plate has no recess)."""
        return 1 if self.assembly_type.endswith("+I") else 2
    @property
    def window_h_min(self) -> float:
        """MMC winding-window height of ONE half: the directly
        toleranced datasheet dim F (no double tolerance stack)."""
        return self.window_mmc if self.window_mmc is not None else \
            self.window_nom - self.window_tol                      # 1.5
    @property
    def window_total_min(self) -> float:
        """MMC winding-window height of the ASSEMBLY."""
        return self.wound_halves * self.window_h_min
    @property
    def window_total_nom(self) -> float:
        return self.wound_halves * self.window_nom
    @property
    def window_h_nom(self) -> float:
        return self.window_nom                                     # 1.6
    @property
    def plate_nom(self) -> float:
        """Back-plate thickness, DERIVED: half height minus window."""
        return self.half_h_nom - self.window_nom                   # 2.0


@dataclass
class Margins:
    """Clearance rules (mm). Diametral for pcb2core_*, radial for cu2pcb_*."""
    # PCB cutout to core, diametral, against the MMC core (CoreDims
    # .bd/.din/.dout/.a properties resolve to worst-case material
    # condition), so these are guaranteed floors, realized only when
    # the core piece is at its material limit. v7.1 platform decision:
    # 0.15 across the board, contingent on the fab-drawing note
    # requiring <= +/-0.1 mm on internal routed cutouts.
    pcb2core_bd:   float = 0.15   # outer-leg slot height clearance
    pcb2core_din:  float = 0.15   # center-pole hole clearance
    pcb2core_dout: float = 0.15   # PCB stays inside winding window by this much
    pcb2core_a:    float = 0.15   # overall cutout clearance
    pcb2core_c:    float = 0.15   # v7.6: board neck stays inside the leg
                                  # opening (dim C) by this much; unused when
                                  # the core lists no leg opening
    # Copper to PCB edge, radial (v7.1: 0.3, above the 0.25 mm
    # IPC-2221 working minimum to routed edges):
    cu2pcb_in:     float = 0.3    # copper to inner PCB edge
    cu2pcb_out:    float = 0.3    # copper to outer PCB edge
    # Copper to copper (slit width), and via termination:
    cu2cu:         float = 0.3    # v7.6: 0.3 with conformal coating, a
                                  # design value (v7.9.1 wording: IPC-2221
                                  # Table 6-1 column A5 allows 0.13 mm at
                                  # 31-50 V). Uncoated external copper (B2)
                                  # needs 0.6 in that band: the desktop app
                                  # switches the value with the checkbox.
    conformal_coated: bool = True # records which column cu2cu was set from;
                                  # no calculation reads it
    via_area_dia:  float = 2.3    # v6.1: fits the 4-via "+"
    # Real plated vias (v6). Each via SITE holds `vias_per_site` drilled
    # barrels of `via_drill_mm` with `via_plating_um` copper wall,
    # spaced (drill + 0.5) mm along the ring tangent. Set
    # via_drill_mm=None for the legacy solid-cylinder model (used by
    # the pre-v6 FEA validation campaign).
    via_drill_mm:   float = 0.5
    via_plating_um: float = 35.0
    vias_per_site:  int   = 4
    # Vertical copper-to-core clearance, applied at BOTH the top and bottom
    # of the stack (outermost copper to core plate inner face):
    cu2core_z:     float = 0.2
    pcb_h_tol:     float = 0.10   # +10% PCB build-height tolerance,
                                  # applied to the stack in fit checks
    # Optional overrides; None -> via_area_dia / 2
    r_fillet_outer: float = None  # concave fillet at outer-circle junctions
    r_round_inner:  float = None  # convex round at inner-circle junctions
    # v7.6: corner radius of the board cut-out for the outer legs (all
    # eight right-angle corners). None = automatic: the maker's
    # recommended cut-out radius when the sheet lists one, otherwise the
    # smaller core corner radius minus 0.2 mm (the rule behind the
    # Ferroxcube R0.8 core / R0.6 cut-out pairs), not below 0.25 mm unless
    # the ferrite radius is smaller still. See cutout_corner_radius().
    slot_radius_mm: float = None


# ------------------------------------------------------------------------------
# 2. DERIVED DIMENSIONS
# ------------------------------------------------------------------------------

@dataclass
class Derived:
    bd_pcb: float; din_pcb: float; dout_pcb: float; a_pcb: float
    r_in_win: float; r_out_win: float; r_bd_win: float
    half_slit: float; x_tab: float; y_tab_top: float
    r_cap: float; r_fo: float; r_ri: float
    max_stack_mm: float
    via_drill_mm: float = 0.5; via_plating_um: float = 35.0
    vias_per_site: int = 4
    slot_radius_mm: float = 0.0       # cut-out corner radius in use
    slot_radius_basis: str = "entered"
    c_pcb: float = None               # board neck inside the leg opening; None = no leg-tip flat
    # MMC ferrite leg in plan: half width, half depth, window radius,
    # half leg opening (or None), outer corner radius, leg-tip corner radius
    core_leg_mmc_mm: tuple = None
    core_fit_clearance_mm: float = None
    core_fit_target_mm: float = None
    core_fit_at: str = None
    core_fit_core_xy: tuple = None
    core_fit_slot_xy: tuple = None
    # v7.10.1: the same distance with the flat-to-arc junction of the cut-out rounded
    # as a cutter of the corner radius leaves it (None: no such junction to round)
    core_fit_routed_mm: float = None
    core_fit_routed_at: str = None

    @property
    def core_fit_ok(self):
        if self.core_fit_clearance_mm is None:
            return None
        return self.core_fit_clearance_mm + 1e-8 >= self.core_fit_target_mm



def derive(core: CoreDims, m: Margins) -> Derived:
    if m.slot_radius_mm is not None and (
            not isinstance(m.slot_radius_mm, (int, float, np.integer, np.floating))
            or isinstance(m.slot_radius_mm, (bool, np.bool_))):
        raise ValueError("Cut-out corner radius must be finite and nonnegative.")
    for name, value in vars(m).items():
        if name == "conformal_coated":
            if not isinstance(value, (bool, np.bool_)):
                raise ValueError("conformal_coated must be true or false")
            continue
        if value is not None and (not np.isfinite(value) or value < 0):
            raise ValueError(f"{name} must be finite and nonnegative")
    if m.via_area_dia <= 0 or m.cu2cu <= 0:
        raise ValueError("via landing diameter and copper slit must be positive")
    if m.via_drill_mm is not None:
        if not isinstance(m.vias_per_site, int) or not 1 <= m.vias_per_site <= 4:
            raise ValueError("vias_per_site must be an integer from 1 to 4")
        if not 0 < 2 * m.via_plating_um / 1000 < m.via_drill_mm:
            raise ValueError("via plating must be positive and less than the drill radius")
    for name, value in (("core depth", core.bd), ("post diameter", core.din),
                        ("window diameter", core.dout), ("core width", core.a),
                        ("window height", core.window_total_min)):
        if not np.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be finite and positive")
    for name, value in (("outer corner radius", core.r_outer),
                        ("leg-tip corner radius", core.r_tip)):
        if value is None or not np.isfinite(value) or value < 0:
            raise ValueError(f"core {name} must be finite and nonnegative")
    if core.c is not None and not (np.isfinite(core.c) and 0 < core.c < core.dout):
        raise ValueError("core leg opening must be positive and smaller than the window diameter")
    bd_pcb   = core.bd   + m.pcb2core_bd     # 12.90
    din_pcb  = core.din  + m.pcb2core_din    # 8.35
    dout_pcb = core.dout - m.pcb2core_dout   # 19.65
    a_pcb    = core.a    + m.pcb2core_a      # 23.80
    c_pcb    = None if core.c is None else core.c - m.pcb2core_c   # 17.35
    if c_pcb is not None and c_pcb <= 0:
        raise ValueError("leg-opening margin leaves no board between the outer-leg cut-outs")

    r_in  = din_pcb / 2 + m.cu2pcb_in        # 4.475
    r_out = dout_pcb / 2 - m.cu2pcb_out      # 9.525
    radius, basis = cutout_corner_radius(core, m)
    frame = {"slot_hy": bd_pcb / 2, "slot_x_out": a_pcb / 2,
             "tongue_r": dout_pcb / 2, "slot_radius_mm": radius}
    if c_pcb is not None:
        frame["slot_x_neck"] = c_pcb / 2
    fit, target, at, core_xy, slot_xy = _core_fit(core, m, frame)
    routed = _core_fit_routed(core, m, frame, fit)
    r_bd  = bd_pcb / 2                       # 6.45 = leg-slot half-height (ref)

    d = Derived(
        bd_pcb=bd_pcb, din_pcb=din_pcb, dout_pcb=dout_pcb, a_pcb=a_pcb,
        r_in_win=r_in, r_out_win=r_out, r_bd_win=r_bd,
        half_slit=m.cu2cu / 2,
        x_tab=m.cu2cu / 2 + m.via_area_dia,
        y_tab_top=r_out + m.cu2cu + m.via_area_dia,
        r_cap=m.via_area_dia / 2,
        via_drill_mm=m.via_drill_mm, via_plating_um=m.via_plating_um,
        vias_per_site=m.vias_per_site, slot_radius_mm=radius,
        slot_radius_basis=basis, c_pcb=c_pcb,
        core_leg_mmc_mm=(core.a / 2, core.bd / 2, core.dout / 2,
                         None if core.c is None else core.c / 2,
                         core.r_outer, core.r_tip),
        core_fit_clearance_mm=fit,
        core_fit_target_mm=target, core_fit_at=at, core_fit_core_xy=core_xy,
        core_fit_slot_xy=slot_xy,
        core_fit_routed_mm=None if routed is None else routed[0],
        core_fit_routed_at=None if routed is None else routed[1],
        r_fo=m.r_fillet_outer if m.r_fillet_outer is not None else m.via_area_dia / 2,
        r_ri=m.r_round_inner  if m.r_round_inner  is not None else m.via_area_dia / 2,
        # dual-half sandwich: min window height x2, minus top+bottom margins
        max_stack_mm=(core.window_total_min - 2 * m.cu2core_z)
        / (1.0 + m.pcb_h_tol),
    )
    _validate(d, m)
    return d


def _validate(d: Derived, m: Margins) -> None:
    if d.r_out_win <= d.r_in_win:
        raise ValueError("outer winding radius must exceed inner winding radius")
    if d.half_slit >= d.r_in_win:
        raise ValueError("slit is wider than the inner circle")
    if d.x_tab >= d.r_out_win:
        raise ValueError("tab lies outside the outer circle; reduce via_area_dia")
    if m.via_drill_mm is not None:
        offs = via_cluster_offsets(d)
        need = max(np.hypot(ot, orr) for ot, orr in offs) \
            + m.via_drill_mm / 2 + 0.175
        if need > d.r_cap + 1e-9:
            raise ValueError(
                "via cluster does not fit: %d x %.2f mm drills need a "
                "%.2f mm pad radius but via_area_dia/2 = %.2f. Reduce "
                "vias_per_site or enlarge via_area_dia to %.1f."
                % (m.vias_per_site, m.via_drill_mm, need, d.r_cap,
                   2 * need + 0.05))
    fillet_top = np.sqrt((d.r_out_win + d.r_fo)**2 - (d.x_tab + d.r_fo)**2)
    if d.y_tab_top - d.r_cap <= fillet_top:
        raise ValueError("cap and outer fillet overlap; adjust pad diameter or radii")
    inner_round_top = np.sqrt((d.r_in_win + d.r_ri)**2 - (d.half_slit + d.r_ri)**2)
    if inner_round_top >= d.y_tab_top - d.r_cap:
        raise ValueError("inner round overlaps the termination cap; reduce r_round_inner")
    if d.max_stack_mm <= 0:
        raise ValueError("cu2core_z margin leaves no vertical room in the core window")


# ------------------------------------------------------------------------------
# 3. GEOMETRY CONSTRUCTION (exact boundary trace)
# ------------------------------------------------------------------------------

def _arc(cx, cy, r, a0, a1, n=180):
    """Arc as list of (x, y), angles in radians, a0 -> a1 (direction preserved)."""
    return [(cx + r * np.cos(t), cy + r * np.sin(t))
            for t in np.linspace(a0, a1, n)]


def _winding_primitives(d: Derived, tab_extensions=(0., 0.)) -> list:
    """Canonical copper contour. Arc angles are signed start/end radians."""
    slit, tab = d.half_slit, d.x_tab
    cap, fo, ri = d.r_cap, d.r_fo, d.r_ri
    inner, outer = d.r_in_win, d.r_out_win
    cap_x, cap_y = slit + cap, d.y_tab_top - cap
    extensions = np.asarray(tab_extensions, dtype=float)
    if extensions.shape != (2,) or not np.isfinite(extensions).all() or np.any(extensions < 0):
        raise ValueError("Right and left tab extensions must be two finite, nonnegative lengths in mm.")
    right_y, left_y = cap_y + extensions

    # The fillet centers lie one radius from their straight walls. Their
    # radial projections onto the winding circles are the other tangencies.
    ox = tab + fo
    oy = np.sqrt((outer + fo)**2 - ox**2)
    outer_x, outer_y = ox * outer / (outer + fo), oy * outer / (outer + fo)
    th = np.arctan2(outer_y, outer_x)
    outer_right = np.arctan2(outer_y - oy, outer_x - ox) + 2 * np.pi
    outer_left = np.arctan2(outer_y - oy, ox - outer_x)

    ix = slit + ri
    iy = np.sqrt((inner + ri)**2 - ix**2)
    inner_x, inner_y = ix * inner / (inner + ri), iy * inner / (inner + ri)
    phi_left = np.arctan2(inner_y, -inner_x)
    phi_right = np.arctan2(inner_y, inner_x) + 2 * np.pi
    inner_left = np.arctan2(inner_y - iy, ix - inner_x)
    inner_right = np.arctan2(inner_y - iy, inner_x - ix) + 2 * np.pi

    # Start at the right cap. The concentric arcs traverse the long way
    # around the bore in opposite directions.
    return [
        ("arc", (cap_x, right_y), cap, np.pi, 0.),
        ("line", (tab, right_y), (tab, oy)),
        ("arc", (ox, oy), fo, np.pi, outer_right),
        ("arc", (0., 0.), outer, th, (np.pi - th) - 2 * np.pi),
        ("arc", (-ox, oy), fo, outer_left, 0.),
        ("line", (-tab, oy), (-tab, left_y)),
        ("arc", (-cap_x, left_y), cap, np.pi, 0.),
        ("line", (-slit, left_y), (-slit, iy)),
        ("arc", (-ix, iy), ri, 0., inner_left),
        ("arc", (0., 0.), inner, phi_left, phi_right),
        ("arc", (ix, iy), ri, inner_right, np.pi),
        ("line", (slit, iy), (slit, right_y)),
    ]


def winding_segments(d: Derived, rot_deg: float = 0.0, *, tab_extensions=(0., 0.)) -> list:
    """Closed copper boundary as ('line', start, end) or ('arc', start, mid, end).

    Angles rotate counterclockwise in the model XY plane. Midpoints select
    the intended sweep, including the two major arcs. A zero corner radius
    gives a sharp join. Optional right and left tab extensions lengthen the straight
    walls in local +Y and move their semicircular caps by the same distance.
    """
    if not np.isfinite(rot_deg):
        raise ValueError("Winding rotation must be finite.")
    starts, midpoints = [], {}
    for kind, *data in _winding_primitives(d, tab_extensions):
        if kind == "line":
            start, end = data
            if start != end:
                starts.append(start)
        else:
            center, radius, a0, a1 = data
            if radius > 0 and a0 != a1:
                midpoints[len(starts)] = _circle_point(center, radius, (a0 + a1) / 2)
                starts.append(_circle_point(center, radius, a0))
    starts = list(map(tuple, _rot2d(np.asarray(starts), rot_deg)))
    rotated_mids = _rot2d(np.asarray(list(midpoints.values())), rot_deg)
    mids = dict(zip(midpoints, map(tuple, rotated_mids)))
    # Reuse the following start rather than independently rounding a tangent endpoint.
    segments = []
    for i, start in enumerate(starts):
        end = starts[(i + 1) % len(starts)]
        segments.append(("arc", start, mids[i], end) if i in mids else ("line", start, end))
    return segments


def _sample_winding(d: Derived, max_sagitta_mm: float, step: int = None) -> np.ndarray:
    if max_sagitta_mm is not None and (not np.isfinite(max_sagitta_mm) or max_sagitta_mm <= 0):
        raise ValueError("Maximum chord deviation must be finite and positive.")
    points = []
    for kind, *data in _winding_primitives(d):
        if kind == "line":
            start, end = data
            if max_sagitta_mm is None:
                points.append(end)             # original analysis-array convention
            elif start != end:
                points.append(start)
            continue
        center, radius, a0, a1 = data
        count = 720 if center == (0., 0.) else 180
        if max_sagitta_mm is None:
            points.extend(_arc(*center, radius, a0, a1, n=count))
        elif radius > 0 and a0 != a1:
            # sagitta = 2 r sin²(delta/4). A major arc needs at least two
            # chords, even when a very loose tolerance is requested.
            delta = 4 * np.arcsin(np.sqrt(min(max_sagitta_mm / (2 * radius), 0.5)))
            chords = max(1, int(np.ceil(abs(a1 - a0) / delta)))
            if step is not None:
                chords = max(chords, int(np.ceil((count - 1) / step)))
            angles = np.linspace(a0, a1, chords, endpoint=False)
            points.extend(np.column_stack((center[0] + radius * np.cos(angles),
                                           center[1] + radius * np.sin(angles))))
    if max_sagitta_mm is not None:
        points.append(points[0])
    return np.asarray(points)


def build_outline(d: Derived, *, max_sagitta_mm: float = None) -> np.ndarray:
    """Closed XY array sampled from the analytic boundary.

    The default preserves the point order and density used by the analysis.
    A positive sagitta in mm bounds the arc-to-chord deviation for polygon
    consumers and retains all tangent junctions.
    """
    return _sample_winding(d, max_sagitta_mm)


# ------------------------------------------------------------------------------
# 3b. CORE OUTLINE AT MAXIMUM MATERIAL CONDITION (plan view)
# ------------------------------------------------------------------------------

def core_leg_frame(core: CoreDims, mmc: bool = True) -> dict:
    """Plan-view frame of one outer leg, in the keys the routed cut-out uses.

    The ferrite leg and the board cut-out around it are the same family of
    shape (window arc, leg-tip flat, long sides, outside face, radiused
    corners), so one set of line/arc primitives serves both: see
    _route_primitives(). mmc=True gives the largest ferrite (widest and
    deepest leg, smallest window and leg opening); mmc=False the nominal part
    used for drawings, mating areas and field-solver exports.
    """
    if mmc:
        hx, hy, Rw, c = core.a / 2, core.bd / 2, core.dout / 2, core.c
    else:
        hx, hy, Rw, c = core.a_nom / 2, core.bd_nom / 2, core.dout_nom / 2, core.c_nom
    frame = {"slot_x_out": hx, "slot_hy": hy, "tongue_r": Rw,
             "slot_radius_mm": core.r_outer, "slot_radius_tip": core.r_tip}
    if c is not None:
        frame["slot_x_neck"] = c / 2
    return frame


def core_outline_mmc(core: CoreDims, r_corner: float = None, mmc: bool = True,
                     max_sagitta_mm: float = 0.002):
    """Plan-view core outline at MMC: largest solid, smallest window.

    MMC values (ER23/3.6/13): pole dia = din_nom + tol = 8.2
                              window dia = dout_nom - tol = 19.8
                              depth      = bd_nom + tol   = 12.75
                              width      = a_nom + tol    = 23.65
                              leg opening = C min         = 17.5
    v7.6: each outer leg is drawn from every listed dimension - the window
    arc, the leg-tip flat at half the leg opening, and the datasheet corner
    radii - instead of the earlier sharp-cornered leg whose arc ran to the
    long side. r_corner, when given, overrides both radii (0 = sharp);
    leave it at None for the real part. mmc=False returns the nominal part.
    max_sagitta_mm is the largest chord error of the sampled arcs (the
    drawing asks for a finer one so a zoomed corner stays round).
    Returns (list_of_leg_polygons, pole_radius, half_depth, half_width).
    """
    frame = core_leg_frame(core, mmc)
    if r_corner is not None:
        frame["slot_radius_mm"] = frame["slot_radius_tip"] = r_corner
    legs = [_slot_outline(frame, sgn, max_sagitta_mm=max_sagitta_mm) for sgn in (+1, -1)]
    r_p = (core.din if mmc else core.din_nom) / 2      # 4.1  pole radius (MMC)
    return legs, r_p, frame["slot_hy"], frame["slot_x_out"]


def core_plate_outline_mmc(core: CoreDims, mmc: bool = True,
                           max_sagitta_mm: float = 0.002) -> np.ndarray:
    """Closed plan-view outline of the core plate: the overall width by depth
    with the datasheet's outside corner radius (the same four corners the
    outer legs carry). A core with no radius gives the plain rectangle."""
    frame = core_leg_frame(core, mmc)
    hx, hy = frame["slot_x_out"], frame["slot_hy"]
    r = max(0.0, min(float(frame.get("slot_radius_mm") or 0.0), hx, hy))
    if r <= 0:
        return np.array([(-hx, hy), (hx, hy), (hx, -hy), (-hx, -hy), (-hx, hy)])
    step = 2 * np.arccos(max(0.0, 1 - max_sagitta_mm / r))    # angle per chord
    n = max(8, int(np.ceil((np.pi / 2) / step)) + 1)
    pts = []
    for cx, cy, a0 in ((hx - r, hy - r, np.pi / 2), (hx - r, -hy + r, 0.0),
                       (-hx + r, -hy + r, -np.pi / 2), (-hx + r, hy - r, -np.pi)):
        pts += _arc(cx, cy, r, a0, a0 - np.pi / 2, n=n)       # clockwise from the top
    pts.append(pts[0])
    return np.array(pts)


# ------------------------------------------------------------------------------
# 4. RENDERING
# ------------------------------------------------------------------------------

# Chord error of the ferrite and cut-out outlines painted by render_axes():
# fine enough that a corner still reads as round when the view is zoomed to
# a millimetre across.
DRAWING_SAGITTA_MM = 2e-5


def render_axes(ax, d: Derived, outline: np.ndarray,
                core: CoreDims = None, annotate: bool = True,
                show_pcb: bool = False, pcb_margin: float = 1.5) -> None:
    """Render the winding (and optional core MMC overlay) onto given axes.

    Shared by the CLI (draw -> PNG) and the GUI (embedded canvas).

    show_pcb (v6.15) overlays the PCB outline in very light green: the
    Edge.Cuts square (via columns + pcb_margin, same rule as every
    export), the centre pole hole at din_pcb, and both leg-slot
    cutouts. With annotate also on, the pcb2core / cu2pcb margin
    callouts are drawn; pcb2core values need the core overlay and are
    skipped when core is None.
    """
    ax.fill(outline[:, 0], outline[:, 1], color="#b87333", alpha=0.9,
            edgecolor="#7a4a1e", linewidth=1.2, zorder=2)

    t = np.linspace(0, 2 * np.pi, 400)
    pcb_half = None
    if show_pcb:
        g = pcb_geometry(d, {"via_ring_r": via_ring_r(d)}, pcb_margin)
        pcb_half = g["half"]
        pcb_kw = dict(color="#65AA86", lw=1.1, alpha=0.95, zorder=1.5)
        h = g["half"]
        ax.plot([-h, h, h, -h, -h], [-h, -h, h, h, -h], **pcb_kw)
        ax.plot(g["hole_r"] * np.cos(t), g["hole_r"] * np.sin(t), **pcb_kw)
        for sgn in (+1, -1):
            so = _slot_outline(g, sgn, max_sagitta_mm=DRAWING_SAGITTA_MM)
            ax.plot(np.append(so[:, 0], so[0, 0]),
                    np.append(so[:, 1], so[0, 1]), **pcb_kw)
    for R in (d.r_in_win, d.r_out_win):
        ax.plot(R * np.cos(t), R * np.sin(t), 'k--', lw=0.7, alpha=0.4, zorder=3)
    for sx in (+1, -1):  # via landing zones (concentric with caps)
        ax.plot(sx * (d.half_slit + d.r_cap) + d.r_cap * np.cos(t),
                d.y_tab_top - d.r_cap + d.r_cap * np.sin(t),
                ':', color='k', lw=0.8, alpha=0.6, zorder=3)

    if core is not None:
        # v7.6.1: the real ferrite, corner radii included (see the header).
        legs, r_pole, hy, hx = core_outline_mmc(core, max_sagitta_mm=DRAWING_SAGITTA_MM)
        for leg in legs:
            ax.fill(leg[:, 0], leg[:, 1], facecolor="0.55", alpha=0.40,
                    edgecolor="0.25", hatch="///", lw=1.0, zorder=4)
        ax.fill(r_pole * np.cos(t), r_pole * np.sin(t), facecolor="0.55",
                alpha=0.40, edgecolor="0.25", hatch="///", lw=1.0, zorder=4)
        plate = core_plate_outline_mmc(core, max_sagitta_mm=DRAWING_SAGITTA_MM)
        ax.plot(plate[:, 0], plate[:, 1],
                color="0.25", lw=0.5, ls=":", alpha=0.5, zorder=4)

    lim = d.y_tab_top * 1.25
    if annotate:
        an = dict(arrowprops=dict(arrowstyle='->', lw=0.8), fontsize=8, color="#1D3138", zorder=6)
        # tangency geometry for arrow targets
        fo_cx = d.x_tab + d.r_fo
        fo_cy = np.sqrt((d.r_out_win + d.r_fo)**2 - fo_cx**2)
        ri_cx = d.half_slit + d.r_ri
        ri_cy = np.sqrt((d.r_in_win + d.r_ri)**2 - ri_cx**2)
        ax.annotate(f"Inner R {d.r_in_win:.3f}",
                    xy=(d.r_in_win * 0.707, -d.r_in_win * 0.707),
                    xytext=(0.97 * lim, -0.85 * lim), ha="right", **an)
        ax.annotate(f"Outer R {d.r_out_win:.3f}",
                    xy=(-d.r_out_win * 0.707, -d.r_out_win * 0.707),
                    xytext=(-0.98 * lim, -0.85 * lim), **an)
        # v6.6: slit text centred on the y-axis -> straight vertical
        # leader that cannot cross the via-cap callout to its right
        ax.annotate(f"Slit {2 * d.half_slit:.2f}",
                    xy=(0, (d.r_out_win + d.y_tab_top) / 2),
                    xytext=(0, 0.94 * lim), ha="center", **an)
        ax.annotate(f"Cap R{d.r_cap:.2f}",
                    xy=(d.half_slit + d.r_cap * 1.7, d.y_tab_top - d.r_cap * 0.3),
                    xytext=(0.97 * lim, 0.97 * lim), ha="right", **an)
        ax.annotate(f"R{d.r_fo:.2f} fillet",
                    xy=(fo_cx - 0.85 * d.r_fo, fo_cy - 0.53 * d.r_fo),
                    xytext=(0.97 * lim, 0.72 * lim), ha="right", **an)
        ax.annotate(f"R{d.r_ri:.2f} round",
                    xy=(-(ri_cx - 0.80 * d.r_ri), ri_cy - 0.60 * d.r_ri),
                    xytext=(-0.98 * lim, 0.55 * lim), **an)
        if core is not None:
            # v6.6: pole text on the -y axis at the r_in/r_out callout
            # row height -> vertical leader that no longer crosses the
            # r_in_win arrow
            ax.annotate(f"pole \u00d8{core.din:.2f} MMC",
                        xy=(0, -core.din / 2),
                        xytext=(0, -0.85 * lim), ha="center", **an)
            ax.annotate(f"window \u00d8{core.dout:.2f} MMC",
                        xy=(core.dout / 2 * 0.94, -core.dout / 2 * 0.34),
                        xytext=(0.97 * lim, -0.30 * lim), ha="right", **an)
        if show_pcb:
            # v6.15 PCB margin callouts, dark green so their leaders read
            # as belonging to the light-green board outline.
            ang = dict(arrowprops=dict(arrowstyle='->', lw=0.8,
                                       color="#2e7d32"),
                       fontsize=8, color="#256544", zorder=6,
                       bbox=dict(facecolor="white", edgecolor="none",
                                 alpha=0.75, pad=1.0))
            cu2pcb_in = d.r_in_win - d.din_pcb / 2
            cu2pcb_out = d.dout_pcb / 2 - d.r_out_win
            # left mid-height band is free of existing callouts: stack
            # the two radial cu2pcb values there, straight leaders.
            ax.annotate(f"cu2pcb_in = {cu2pcb_in:.3f}",
                        xy=(-(d.din_pcb / 2 + cu2pcb_in / 2) * 0.985,
                            0.12 * d.din_pcb),
                        xytext=(-0.98 * lim, 0.30 * lim), **ang)
            ax.annotate(f"cu2pcb_out = {cu2pcb_out:.3f}",
                        xy=(-(d.r_out_win + cu2pcb_out / 2) * 0.995,
                            -0.10 * d.dout_pcb),
                        xytext=(-0.98 * lim, 0.12 * lim), **ang)
            if core is not None:
                # diametral clearances, quoted as the Margins rules are
                pcb2core_din = d.din_pcb - core.din
                top_edge = so[np.isclose(so[:, 1], g["slot_hy"], atol=1e-7), 0]
                ax.annotate(f"Cut-out H {d.bd_pcb:.3f} · R{d.slot_radius_mm:.2f}",
                            xy=(abs(top_edge.mean()), d.bd_pcb / 2),
                            xytext=(0.93 * lim, 0.29 * lim), ha="right",
                            **ang)
                if d.c_pcb is not None and _slot_shape(g)["kind"] == "flat":
                    # v7.6: the board neck beside each leg tip (dim C side)
                    shape = _slot_shape(g)
                    ax.annotate(f"Leg opening {d.c_pcb:.3f}",
                                xy=(-d.c_pcb / 2, -(shape["yj"] + shape["yc"]) / 2),
                                xytext=(-0.98 * lim, -0.52 * lim), **ang)
                ax.annotate(f"pcb2core_din = {pcb2core_din:.2f} diam",
                            xy=(d.din_pcb / 2 * 0.66,
                                d.din_pcb / 2 * 0.75),
                            xytext=(0.97 * lim, 0.52 * lim), ha="right", **ang)

    ax.set_aspect('equal')
    if pcb_half is not None:
        lim = max(lim, pcb_half * 1.06)
    ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim * 1.05)
    ax.axhline(0, color='gray', lw=0.4, alpha=0.5)
    ax.axvline(0, color='gray', lw=0.4, alpha=0.5)
    ax.grid(True, lw=0.3, alpha=0.3)
    ax.set_xlabel("x (mm)", color="#48616B")
    ax.set_ylabel("y (mm)", color="#48616B")
    ax.tick_params(colors="#48616B", labelsize=8)
    for spine in ax.spines.values():
        spine.set_color("#CCD8D8")
    ax.set_title(f"Single-turn winding{' with core at MMC' if core else ''}\n"
                 f"Track {d.r_out_win - d.r_in_win:.3f} mm   ·   "
                 f"Slit {2 * d.half_slit:.2f} mm   ·   Landing Ø{2 * d.r_cap:.2f} mm",
                 fontsize=10, color="#213F48", pad=8)


def draw(d: Derived, outline: np.ndarray, path_png: str,
         core: CoreDims = None, annotate: bool = True,
         show_pcb: bool = False) -> None:
    fig, ax = plt.subplots(figsize=(9, 10))
    render_axes(ax, d, outline, core=core, annotate=annotate, show_pcb=show_pcb)
    fig.tight_layout()
    fig.savefig(path_png, dpi=180)
    plt.close(fig)


# ------------------------------------------------------------------------------
# 6. WINDING PLAN + STACKUP (electrical structure and layer assignment)
# ------------------------------------------------------------------------------

VIA_ENTRY_FACTOR = 1.9   # see winding_dcr; FEA A/B 2026-07-30


def via_current_check(d, plan, stack, I_rms: dict,
                      dT_C: float = 10.0) -> dict:
    """Per-barrel screening estimate with equal sharing at each site.

    Applies the common external-trace chart coefficient to the plated
    cross section. Actual barrel temperature depends on the connected
    copper, board construction, airflow and the complete thermal path.
    """
    if d.via_drill_mm is None:
        raise ValueError("via barrel rating requires a plated drill and wall thickness")
    if not np.isfinite(dT_C) or dT_C <= 0:
        raise ValueError("via temperature rise must be finite and positive")
    unknown = set(I_rms) - {w.name for w in plan.windings}
    if unknown:
        raise ValueError("Via currents supplied for unknown winding(s): " + ", ".join(sorted(unknown)))
    if any(not np.isfinite(i) or i < 0 for i in I_rms.values()):
        raise ValueError("RMS currents must be finite and nonnegative")
    t = d.via_plating_um / 1000.0
    A_mm2 = np.pi * (d.via_drill_mm * t - t * t)
    I_chart = 0.048 * dT_C ** 0.44 * (A_mm2 / 0.00064516) ** 0.725
    out = {"A_barrel_mm2": A_mm2, "I_chart_A": I_chart, "dT_C": dT_C,
           "windings": {}}
    for w in plan.windings:
        Ib = I_rms.get(w.name, 0.0) / d.vias_per_site
        out["windings"][w.name] = {
            "I_per_barrel_A": Ib, "J_A_mm2": Ib / A_mm2,
            "margin": I_chart / Ib if Ib > 0 else float("inf"),
            "ok": bool(Ib <= I_chart)}
    return out


def via_cluster_offsets(d) -> list:
    """Barrel offsets per site as (tangential, radial) mm pairs.

    1-3 barrels: a line along the ring tangent at pitch drill+0.5
    (0.5 mm drill webs). 4 barrels: a "+" - two on the tangent axis,
    two on the radial axis, arm radius (drill+0.5)/sqrt(2) so the
    ADJACENT-arm (diagonal) drill web is exactly 0.5 mm; the pad-fit
    price of the + is that sqrt(2), which is why 4 barrels need
    via_area ~2.3 while 2 fit at 2.0.
    """
    if d.via_drill_mm is None:
        return [(0.0, 0.0)]
    p = d.via_drill_mm + 0.5
    n = d.vias_per_site
    if n <= 3:
        return [((j - (n - 1) / 2.0) * p, 0.0) for j in range(n)]
    if n == 4:
        a = p / np.sqrt(2.0)
        return [(-a, 0.0), (a, 0.0), (0.0, -a), (0.0, a)]
    raise ValueError("vias_per_site supports 1..4 (got %d)" % n)

CU_WEIGHTS_UM = {"0.5 oz": 17.5, "1 oz": 35.0, "2 oz": 70.0, "3 oz": 105.0}

# winding color coding: primaries warm, secondaries cool
_PRI_COLORS = ["#B6503B", "#D59132", "#e377c2", "#8c564b"]
_SEC_COLORS = ["#287C9C", "#2D8268", "#9467bd", "#17becf"]


@dataclass
class Winding:
    """One electrical winding, realized as `turns` single-turn layers."""
    name: str          # "P1", "S2", ...
    role: str          # "primary" | "secondary"
    turns: int         # total turns of THIS winding
    parallel: int = 1  # layers in parallel per turn: paralleled layers of
                       # one turn share the same rotation and chain vias
    axis_deg: float = None   # v6.5: region-axis OVERRIDE (deg, math
                       # convention, +x = 0). None -> computed by
                       # region_axes() from the role and the number of
                       # windings sharing that role.


@dataclass
class WindingPlan:
    """Electrical structure: an explicit list of windings.

    Turns are entered PER WINDING (not a shared value, not a sum), so
    e.g. a 6:1:1 transformer with unequal secondaries is P1=6, S1=1, S2=1.
    total_layers = sum of turns over all windings (one turn per layer).
    """
    kind: str                       # "transformer" | "inductor"
    windings: list                  # list[Winding]
    axis_mode: str = "fit"          # v6.5: "fit" | "split" - see
                                    # region_axes()
    chirality: str = "CW"           # v7.2: "CW" (canonical) | "CCW"
                                    # (in-plane y-mirror twin; see the
                                    # v7.2.0 header entry)

    def validate(self) -> None:
        if self.kind not in ("transformer", "inductor"):
            raise ValueError(f"unknown magnetic type '{self.kind}'")
        if self.axis_mode not in ("fit", "split"):
            raise ValueError(f"unknown axis_mode '{self.axis_mode}' "
                             "(expected 'fit' or 'split')")
        if self.chirality not in ("CW", "CCW"):
            raise ValueError(f"unknown chirality '{self.chirality}' "
                             "(expected 'CW' or 'CCW')")
        if not self.windings:
            raise ValueError("at least one winding is required")
        names = [w.name for w in self.windings]
        if len(set(names)) != len(names):
            raise ValueError("winding names must be unique")
        for w in self.windings:
            if not isinstance(w.name, str) or not w.name.strip() or w.name == BLANK_LAYER:
                raise ValueError("a winding needs a nonblank name other than '-'")
            if w.axis_deg is not None and not np.isfinite(w.axis_deg):
                raise ValueError(f"{w.name}: winding axis must be finite")
            if w.role not in ("primary", "secondary"):
                raise ValueError(f"{w.name}: unknown role '{w.role}'")
            if not (isinstance(w.turns, int) and w.turns >= 1):
                raise ValueError(
                    f"{w.name}: turns must be an integer >= 1 (got {w.turns})")
            if not (isinstance(w.parallel, int) and w.parallel >= 1):
                raise ValueError(
                    f"{w.name}: parallel must be an integer >= 1 "
                    f"(got {w.parallel})")
        n_pri = sum(1 for w in self.windings if w.role == "primary")
        n_sec = sum(1 for w in self.windings if w.role == "secondary")
        if self.kind == "transformer" and (n_pri < 1 or n_sec < 1):
            raise ValueError("transformer requires at least 1 primary AND "
                             "at least 1 secondary winding")
        if self.kind == "inductor" and n_sec > 0:
            raise ValueError("inductor cannot have secondary windings")
        if n_sec > MAX_SECONDARIES:
            raise ValueError(
                "at most %d secondary windings are supported (got %d): "
                "each role owns a 180 deg half of the via ring and the "
                "core leg slots eat ~87 deg of it, so a third chain has "
                "nowhere to land" % (MAX_SECONDARIES, n_sec))
        if n_pri > MAX_PRIMARIES:
            raise ValueError(
                "at most %d primary windings are supported (got %d)"
                % (MAX_PRIMARIES, n_pri))

    @property
    def chi_sign(self) -> float:
        """v7.2: +1.0 for CW (canonical), -1.0 for CCW (y-mirror)."""
        return -1.0 if self.chirality == "CCW" else 1.0

    @property
    def total_layers(self) -> int:
        return sum(w.turns * w.parallel for w in self.windings)

    def turns_of(self, name: str) -> int:
        return next(w.turns for w in self.windings if w.name == name)

    def of_role(self, role: str) -> list:
        return [w for w in self.windings if w.role == role]


def winding_colors(plan: WindingPlan) -> dict:
    """Stable name -> hex color map: primaries warm, secondaries cool."""
    out, ip, isec = {}, 0, 0
    for w in plan.windings:
        if w.role == "primary":
            out[w.name] = _PRI_COLORS[ip % len(_PRI_COLORS)]; ip += 1
        else:
            out[w.name] = _SEC_COLORS[isec % len(_SEC_COLORS)]; isec += 1
    return out


BLANK_LAYER = "-"   # v7.0: sentinel for an intentionally empty copper layer


@dataclass
class Stackup:
    """Layer assignment, top to bottom. Single turn per layer only (for now).

    Copper weight and dielectric thickness are GLOBAL for the whole stack.

    layer_windings   winding name per copper layer, or BLANK_LAYER ("-")
                     for an intentionally empty layer (v7.0). The list
                     length is the UTILIZED layer count; it may exceed
                     plan.total_layers by the number of blanks. A blank
                     still occupies its copper thickness in z (the
                     platform stackup is fixed), but produces no coil,
                     no MMF step, no ACR layer, no capacitance
                     electrode and no artwork in any export.
    layer_turns      v7.0 OPTIONAL explicit turn per layer (same length,
                     None or 0 on blanks). None -> legacy rule: the k-th
                     occurrence of a winding top-to-bottom is turn
                     k // parallel + 1. With the list, each turn of each
                     winding must appear exactly `parallel` times, in
                     ANY layer order - e.g. a 2T x 2p palindrome
                     [1, 2, 2, 1].
    cu_weight        CU_WEIGHTS_UM key, applied to every layer
    dielectric_mm    dielectric gap between every adjacent layer pair
    er, tan_d        dielectric permittivity and loss tangent (see
                     DIELECTRICS presets), used by the capacitance tools
    """
    layer_windings: list
    cu_weight: str = "2 oz"
    dielectric_mm: float = 0.127   # 5 mil polyimide (v6.2 default)
    er: float = 4.4               # dielectric relative permittivity
    tan_d: float = 0.020          # dielectric loss tangent
    diel_name: str = "FR4"        # material label, used by the exporters
    layer_turns: list = None      # v7.0, see docstring

    def validate(self, plan: WindingPlan) -> None:
        plan.validate()
        if not np.isfinite(self.er) or self.er < 1:
            raise ValueError("relative permittivity must be finite and at least 1")
        if not np.isfinite(self.tan_d) or self.tan_d < 0:
            raise ValueError("dielectric loss tangent must be finite and nonnegative")
        n = plan.total_layers
        n_blank = sum(1 for nm in self.layer_windings if nm == BLANK_LAYER)
        if len(self.layer_windings) - n_blank != n:
            raise ValueError(
                f"expected {n} winding layers, got "
                f"{len(self.layer_windings) - n_blank} "
                f"({len(self.layer_windings)} utilized incl. {n_blank} "
                f"blank)")
        if self.cu_weight not in CU_WEIGHTS_UM:
            raise ValueError(f"unknown copper weight '{self.cu_weight}'")
        if not (isinstance(self.dielectric_mm, (int, float))
                and np.isfinite(self.dielectric_mm) and self.dielectric_mm > 0):
            raise ValueError(f"dielectric thickness must be > 0 "
                             f"(got {self.dielectric_mm})")
        counts = {w.name: 0 for w in plan.windings}
        for nm in self.layer_windings:
            if nm == BLANK_LAYER:
                continue
            if nm not in counts:
                raise ValueError(f"layer assigned to unknown winding '{nm}'")
            counts[nm] += 1
        bad = [f"{w.name}: assigned {counts[w.name]}, needs "
               f"{w.turns * w.parallel} ({w.turns} turns x {w.parallel} "
               f"parallel)"
               for w in plan.windings
               if counts[w.name] != w.turns * w.parallel]
        if bad:
            raise ValueError("layer assignment does not match winding turns "
                             "-> " + "; ".join(bad))
        if self.layer_turns is not None:
            if len(self.layer_turns) != len(self.layer_windings):
                raise ValueError(
                    "layer_turns length %d != layer count %d"
                    % (len(self.layer_turns), len(self.layer_windings)))
            per = {w.name: {} for w in plan.windings}
            turns_of = {w.name: w.turns for w in plan.windings}
            for nm, t in zip(self.layer_windings, self.layer_turns):
                if nm == BLANK_LAYER:
                    continue
                if not (isinstance(t, int) and 1 <= t <= turns_of[nm]):
                    raise ValueError(
                        f"{nm}: layer turn must be an integer in "
                        f"1..{turns_of[nm]} (got {t!r})")
                per[nm][t] = per[nm].get(t, 0) + 1
            for w in plan.windings:
                bad_t = [f"turn {t}: {per[w.name].get(t, 0)}x (needs "
                         f"{w.parallel}x)"
                         for t in range(1, w.turns + 1)
                         if per[w.name].get(t, 0) != w.parallel]
                if bad_t:
                    raise ValueError(
                        f"{w.name}: each turn must appear exactly "
                        f"{w.parallel} time(s) in layer_turns -> "
                        + "; ".join(bad_t))

    def turns_map(self, plan: WindingPlan) -> list:
        """Per-layer turn numbers (None on blanks): layer_turns when
        given, else the legacy occurrence rule."""
        if self.layer_turns is not None:
            return [None if nm == BLANK_LAYER else t
                    for nm, t in zip(self.layer_windings, self.layer_turns)]
        par = {w.name: w.parallel for w in plan.windings}
        seen, out = {}, []
        for nm in self.layer_windings:
            if nm == BLANK_LAYER:
                out.append(None)
                continue
            k = seen.get(nm, 0)
            seen[nm] = k + 1
            out.append(k // par[nm] + 1)
        return out

    def total_thickness_mm(self) -> float:
        n = len(self.layer_windings)
        return (n * CU_WEIGHTS_UM[self.cu_weight] / 1000.0
                + (n - 1) * self.dielectric_mm)


def stack_height_mm(n_layers: int, cu_weight: str,
                    dielectric_mm: float) -> float:
    """Physical stack height: n copper layers + (n-1) dielectric gaps."""
    return (n_layers * CU_WEIGHTS_UM[cu_weight] / 1000.0
            + (n_layers - 1) * dielectric_mm)


def max_layers_fit(d: Derived, cu_weight: str, dielectric_mm: float) -> int:
    """Max copper layers fitting the dual-half core window (see Derived
    .max_stack_mm): n*t_cu + (n-1)*t_diel <= max_stack."""
    t = CU_WEIGHTS_UM[cu_weight] / 1000.0
    return max(0, int(np.floor((d.max_stack_mm + dielectric_mm)
                               / (t + dielectric_mm) + 1e-9)))


def render_stack_axes(ax, plan: WindingPlan, stack: Stackup) -> None:
    """Cross-section preview of the stackup, to scale, color coded by winding.

    Shared by the GUI preview canvas and any CLI/report use.
    """
    from matplotlib.patches import Rectangle
    colors = winding_colors(plan)
    t = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0
    g = stack.dielectric_mm
    total = stack.total_thickness_mm()
    tmap = stack.turns_map(plan)
    par = {w.name: w.parallel for w in plan.windings}
    y = total
    for i, nm in enumerate(stack.layer_windings):
        if nm == BLANK_LAYER:
            ax.add_patch(Rectangle((0, y - t), 1, t, facecolor="#d9d9d9",
                                   edgecolor="k", lw=0.4, hatch="..."))
            ax.text(1.06, y - t / 2, f"L{i + 1}  (blank)", va="center",
                    fontsize=8, color="#777777")
        else:
            ax.add_patch(Rectangle((0, y - t), 1, t, facecolor=colors[nm],
                                   edgecolor="k", lw=0.4))
            lbl = f"L{i + 1}  {nm}"
            if par[nm] > 1 or stack.layer_turns is not None:
                lbl += f"  T{tmap[i]}"
            ax.text(1.06, y - t / 2, lbl, va="center", fontsize=8)
        y -= t
        if i < len(stack.layer_windings) - 1:
            ax.add_patch(Rectangle((0, y - g), 1, g, facecolor="#f0ead6",
                                   edgecolor="#cccccc", lw=0.3))
            y -= g
    ax.set_xlim(-0.35, 1.9)
    ax.set_ylim(-0.05 * total, 1.05 * total)
    ax.set_xticks([])
    ax.set_ylabel("mm")
    ax.set_title(f"Stackup preview - total {total:.3f} mm\n"
                 f"cu {stack.cu_weight} "
                 f"({CU_WEIGHTS_UM[stack.cu_weight]:g} um/layer), "
                 f"dielectric {g:g} mm", fontsize=9)


# ------------------------------------------------------------------------------
# 7. 3D STACK ASSEMBLY (coil rotations + via chaining)
# ------------------------------------------------------------------------------
# Conventions (viewed from +z): +x right, +y up. All coils carry CLOCKWISE
# current (in via = tab clockwise of the slit axis, out via = counter-cw tab).
# Primary via region: bottom half (-y axis). Secondary via region: top (+y).
#
# The canonical coil (slit along +y) has its via centers at +/- theta_v from
# the slit axis, theta_v = atan2(half_slit + r_cap, y_tab_top - r_cap).
# Rotating a coil by exactly 2*theta_v lands its out pad on the neighbor
# coil's in pad, so an n-turn winding forms an n+1 via chain with angular
# pitch 2*theta_v, centered on the region axis (y-symmetric):
#   via k     (k = 0..n):  axis + s*(2k - n) * theta_v
#   turn j    (j = 1..n):  coil rotation = axis - 90 + s*(2j - 1 - n) * theta_v
# where s = WindingPlan.chi_sign (v7.2): +1 for CW (canonical), -1 for
# CCW - the in-plane y-mirror. Computed region axes mirror A -> 180 - A
# in region_axes(); the canonical outline is y-symmetric, so those two
# substitutions ARE the complete per-layer mirror (layer order fixed).
# Middle turn of an odd-n winding sits exactly on the axis (the "horseshoe");
# even n puts the middle VIA exactly on the axis. Turn j > mid is a CCW
# rotation of the mid turn, j < mid is CW. Via k=0 is the winding IN terminal
# (enters turn 1), via k=n is the OUT terminal (leaves turn n); vias in
# between link turn k to turn k+1 across their layers.

MAX_PRIMARIES = 2
MAX_SECONDARIES = 2

# Each ROLE owns one 180 deg half of the via ring, centred here.
_REGION_CENTER_DEG = {"primary": 270.0, "secondary": 90.0}


def via_ring_r(d: Derived) -> float:
    """Radius of the via-pad centre ring (mm)."""
    return float(np.hypot(d.half_slit + d.r_cap, d.y_tab_top - d.r_cap))


def pad_half_angle_deg(d: Derived) -> float:
    """Angular half-width of a via landing pad seen from the core axis."""
    return float(np.degrees(np.arcsin(min(d.r_cap / via_ring_r(d), 1.0))))


@lru_cache(maxsize=128)
def _rounded_slot_limit(Rv, pad, ht, xo, R, r, xn=None):
    """Last first-quadrant angle at which a ring-center pad touches the slot.

    Offsetting the routed opening by the landing-pad radius reduces the
    tongue radius and increases each finished fillet by that pad radius.
    Where the core has a leg-tip flat (xn), the board neck moves in by the
    pad radius too and the flat-to-arc junction, sharp in the route, becomes
    an arc of the pad radius about that junction.
    Intersect its exact line/arc boundary with the ring of possible centers.
    """
    expanded = {"slot_hy": ht + pad, "slot_x_out": xo + pad,
                "tongue_r": R - pad, "slot_radius_mm": r + pad}
    if xn is not None:
        expanded.update(slot_x_neck=xn - pad, slot_junction_r=pad)
    intersections = []
    for kind, origin, *params in _route_primitives(expanded):
        c = np.asarray(origin)
        if kind == "line":
            v = np.asarray(params[0]) - c
            a = np.dot(v,v)
            b = np.dot(c,v)
            discr = b*b - a*(np.dot(c,c) - Rv*Rv)
            if discr < -1e-9:
                continue
            for u in ((-b-np.sqrt(max(discr,0.)))/a, (-b+np.sqrt(max(discr,0.)))/a):
                if -1e-10 <= u <= 1+1e-10:
                    intersections.append(c+u*v)
        else:
            rad, start, sweep = params
            distance = np.hypot(*c)
            if distance == 0:
                if abs(rad-Rv) < 1e-10:
                    intersections.extend([_circle_point(c,rad,start), _circle_point(c,rad,start+sweep)])
                continue
            cosine = (Rv*Rv + distance*distance - rad*rad)/(2*Rv*distance)
            if abs(cosine) > 1+1e-10:
                continue
            half = np.arccos(np.clip(cosine,-1,1))
            center_angle = np.arctan2(c[1],c[0])
            for theta in (center_angle-half, center_angle+half):
                q = Rv*np.array([np.cos(theta),np.sin(theta)])
                delta = np.arctan2(q[1]-c[1],q[0]-c[0]) - start
                travel = (np.sign(sweep)*delta) % (2*np.pi)
                if travel <= abs(sweep)+1e-9 or 2*np.pi-travel < 1e-9:
                    intersections.append(q)
    return max((float(np.degrees(np.arctan2(y,x))) for x,y in intersections
                if x >= -1e-9 and y >= 0.), default=0.)


def slot_margin_deg(d: Derived) -> float:
    """Angle from the +/-x axis at which a via PAD first clears the core
    leg-slot cutout.

    The outer-leg cut-outs remove the board in the band |y| <= bd_pcb/2
    between the dout_pcb tongue arc (and, where the core lists a leg
    opening, the neck flat at |x| = c_pcb/2) and |x| = a_pcb/2. The via
    ring normally sits beyond the tongue, so a pad is on board only once
    its centre has left that opening grown by the pad radius.

    Returns that limiting phi in degrees (0 if the whole ring, pad
    included, stays inside the tongue and the cut-outs are irrelevant).
    """
    Rv = via_ring_r(d)
    if Rv + d.r_cap <= d.dout_pcb / 2:
        return 0.0
    if pad_slot_margin_mm(d, 90.0) < 0:
        raise ValueError(
            "via ring r = %.3f mm cannot clear the outer-leg cut-outs "
            "at ANY angle; the via pads have no board to land on" % Rv)
    # v7.6: one exact path for every cut-out. The opening is bounded by the
    # leg-tip flat where the core lists a leg opening, which returns the
    # board beside each leg tip to the via ring.
    return _rounded_slot_limit(Rv, d.r_cap, d.bd_pcb / 2, d.a_pcb / 2,
                               d.dout_pcb / 2, d.slot_radius_mm,
                               None if d.c_pcb is None else d.c_pcb / 2)


def pad_slot_margin_mm(d: Derived, angle_deg: float) -> float:
    """Signed clearance (mm) from a via pad at `angle_deg` to the core
    leg-slot cutout. Positive = pad fully on board.

    Compute the site-center distance to the nearest actual line or arc and
    subtract the full landing radius.
    """
    angle = np.radians(angle_deg)
    center = via_ring_r(d) * np.array([[np.cos(angle), np.sin(angle)]])
    signed, _ = _point_slot_distance(_route_frame(d), center)
    return float(-signed[0] - d.r_cap)


def winding_span_deg(d: Derived, turns: int) -> float:
    """Half-angle of copper+pad a `turns`-turn chain occupies about its
    region axis: the terminal via sits at turns*theta_v, and its pad
    adds pad_half_angle_deg on top."""
    return turns * via_pitch_deg(d) + pad_half_angle_deg(d)


def min_web_deg(d: Derived, m_cu2cu: float = None) -> float:
    """Minimum angular gap between via columns of DIFFERENT windings so
    their pads keep a cu2cu web.

    Chord between pad centres must reach 2*r_cap + cu2cu. Within one
    winding the chain pitch 2*theta_v already delivers exactly that
    (that IS how theta_v is constructed), so this returns 2*theta_v
    whenever cu2cu is the design value - it is computed rather than
    assumed so a changed cu2cu propagates.
    """
    if m_cu2cu is None:
        m_cu2cu = 2.0 * d.half_slit
    Rv = via_ring_r(d)
    q = (2 * d.r_cap + m_cu2cu) / (2 * Rv)
    if q >= 1.0:
        raise ValueError("via pads cannot be separated on this ring")
    return float(2 * np.degrees(np.arcsin(q)))


def slot_free_arc(d: Derived, role: str) -> tuple:
    """(start, end) degrees of the arc in this role's half of the via
    ring that actually has board under it.

    The outer-leg cut-outs clip slot_margin_deg() off BOTH ends of the
    180 deg half. Everything between the returned angles can host via pads.
    """
    C = _REGION_CENTER_DEG[role]
    lo = slot_margin_deg(d)
    return (C - (90.0 - lo), C + (90.0 - lo))


def suggest_region_axes(d: Derived, plan: WindingPlan, role: str) -> dict:
    """Solve the region axes for one role.

    Two rules, selected by WindingPlan.axis_mode:

      "split" - divide the role's full 180 deg half into k equal sectors
                and take each bisector (k=1 -> 90 / 270; k=2 -> 45 / 135
                for the secondaries). Geometrically naive: on ER-class
                cores the diagonals point straight at the leg cutouts.

      "fit"   - center chains in equal sectors of the slot-free arc.
                If two unequal chains need more room, place their terminal
                centers with equal angular spare space at the boundaries
                and between chains after allowing the copper web.
                A single winding stays centered at 90 or 270 degrees.

    Returns {"requested", "fitted", "feasible", "arc", "shift_deg",
    "reason"}. "requested" is always the naive 180 deg split so the
    report can state what was asked for and what was used.
    """
    ws = plan.of_role(role)
    k = len(ws)
    C = _REGION_CENTER_DEG[role]
    req = [C + 90.0 * (2 * i - (k - 1)) / k for i in range(k)]
    if k == 0:
        return {"requested": [], "fitted": [], "feasible": True,
                "arc": None, "shift_deg": 0.0, "reason": None}

    a0, a1 = slot_free_arc(d, role)
    half_arc = (a1 - a0) / 2.0
    sector = 2.0 * half_arc / k
    fitted = [a0 + (2 * i + 1) * half_arc / k for i in range(k)]
    tv = via_pitch_deg(d)
    web = min_web_deg(d)
    spans = [w.turns * tv for w in ws]  # axis to terminal via center
    # slot_free_arc already includes the complete pad radius, so its
    # endpoints delimit *centers*. Keep the familiar equal-sector axes
    # when feasible; otherwise distribute the spare arc around unequal chains.
    if k == 2 and (fitted[0] - spans[0] < a0 or fitted[1] + spans[1] > a1
                   or fitted[1] - spans[1] - fitted[0] - spans[0] < web):
        spare = (a1 - a0 - 2 * sum(spans) - web) / 3.0
        if spare >= -1e-9:
            fitted = [a0 + max(spare, 0.0) + spans[0],
                      a1 - max(spare, 0.0) - spans[1]]
    reasons = []
    for w, axis, span in zip(ws, fitted, spans):
        if axis - span < a0 - 1e-9 or axis + span > a1 + 1e-9:
            reasons.append(f"{w.name} via centers extend beyond the "
                           f"slot-free arc {a0:.2f}–{a1:.2f} deg")
    for i in range(k - 1):
        gap = fitted[i + 1] - spans[i + 1] - fitted[i] - spans[i]
        if gap < web - 1e-9:
            reasons.append(f"{ws[i].name} and {ws[i + 1].name} leave "
                           f"{gap:.2f} deg between nearest via centers; "
                           f"{web:.2f} deg is required")
    ok = not reasons
    shift = max(abs(f - r) for f, r in zip(fitted, req)) if k else 0.0
    note = None
    if ok and shift > 1e-9:
        note = ("axes %s deg fit the winding spans and pad spacing "
                "within the %.2f–%.2f deg slot-free arc"
                % ("/".join("%.2f" % v for v in fitted), a0, a1))
    return {"requested": req, "fitted": fitted, "feasible": ok,
            "arc": (a0, a1), "sector_deg": sector, "shift_deg": shift,
            "reason": ("; ".join(reasons) if reasons else note)}


def region_axes(d: Derived, plan: WindingPlan) -> dict:
    """Region axis (deg) per winding name, plus the fitting record.

    Returns (axes, info) where axes maps winding name -> axis in degrees
    and info maps role -> the suggest_region_axes() dict. A winding with
    an explicit Winding.axis_deg keeps it verbatim (and is excluded from
    the shift bookkeeping - you asked for that angle, you get it).

    axis_mode:
      "fit"   - equal-split bisectors, pushed symmetrically outward to
                the nearest feasible axes when the leg slots demand it
      "split" - the literal bisectors; assemble_stack3d() then raises if
                a pad lands in a slot
    """
    axes, info = {}, {}
    for role in ("primary", "secondary"):
        ws = plan.of_role(role)
        if not ws:
            continue
        sug = suggest_region_axes(d, plan, role)
        use = sug["fitted"] if plan.axis_mode == "fit" else sug["requested"]
        if plan.chirality == "CCW":
            # v7.2: in-plane y-mirror - computed axes map A -> 180 - A.
            # Feasibility is mirror-invariant (the slot-free arc is
            # symmetric about the role center), so the CW verdict,
            # sector and shift bookkeeping carry over unchanged; the
            # reported angle lists are mirrored so the axis-fitting
            # record matches the artwork actually built.
            sug = dict(sug)
            sug["requested"] = [(180.0 - a) % 360.0
                                for a in sug["requested"]]
            sug["fitted"] = [(180.0 - a) % 360.0 for a in sug["fitted"]]
            use = [(180.0 - a) % 360.0 for a in use]
        info[role] = sug
        for w, a in zip(ws, use):
            axes[w.name] = float(w.axis_deg if w.axis_deg is not None
                                 else a)
    return axes, info


def _site_barrels(d: Derived, angle_deg: float) -> list:
    """Physical centers and outside radii of the barrels at one site (mm)."""
    angle = np.radians(angle_deg)
    cos_a, sin_a = np.cos(angle), np.sin(angle)
    site_r = via_ring_r(d)
    barrel_r = 0.85 * d.r_cap if d.via_drill_mm is None else d.via_drill_mm / 2
    return [((site_r + radial) * cos_a - tangent * sin_a,
             (site_r + radial) * sin_a + tangent * cos_a, barrel_r)
            for tangent, radial in via_cluster_offsets(d)]


_VIA_CHECK_CACHE = {}


def _distances_to_polygon(points, polygon):
    """Minimum distance from each point to a closed polygon boundary (mm)."""
    edges = np.roll(polygon, -1, axis=0) - polygon
    lengths_sq = np.maximum(np.einsum("ij,ij->i", edges, edges), 1e-30)
    distances = []
    # Keep memory bounded for dense copper outlines.
    for start in range(0, len(points), 64):
        delta = points[start:start + 64, None, :] - polygon
        projection = np.clip(np.einsum("ijk,jk->ij", delta, edges) / lengths_sq, 0, 1)
        delta -= projection[:, :, None] * edges
        distances.extend(np.sqrt(np.min(np.einsum("ijk,ijk->ij", delta, delta), axis=1)))
    return np.asarray(distances)


def _polygon_route_distance(xy, g, side):
    """Closest points between a copper polygon and the *true* routed lines/arcs."""
    edges = np.roll(xy, -1, axis=0) - xy
    lengths = np.maximum(np.einsum("ij,ij->i",edges,edges),1e-30)
    best = (np.inf, None, None)
    def consider(p, q):
        nonlocal best
        if len(p):
            dist = np.hypot(*(p-q).T)
            i = int(np.argmin(dist))
            if dist[i] < best[0]:
                best = (float(dist[i]), tuple(p[i]), tuple(q[i]))

    for prim in _route_primitives(g, side):
        kind, start, *args = prim
        consider(xy, _project_points(xy,prim))
        if kind == "line":
            endpoints = (start, args[0])
        else:
            r, angle, sweep = args
            endpoints = (_circle_point(start,r,angle), _circle_point(start,r,angle+sweep))
            # Between endpoints, a segment and a circular arc are closest
            # on their common normal. Test that foot as well as crossings.
            center = np.asarray(start)
            u = np.einsum("ij,ij->i", center-xy,edges) / lengths
            mask = (u > 0) & (u < 1)
            foot = xy[mask] + u[mask,None]*edges[mask]
            consider(foot, _project_points(foot,prim))
            delta = xy-center
            discr = u*u - (np.einsum("ij,ij->i",delta,delta)-r*r)/lengths
            good = discr >= 0
            for sign in (-1,1):
                root = u + sign*np.sqrt(np.maximum(0.,discr))
                active = good & (root >= 0) & (root <= 1)
                crossings = xy[active]+root[active,None]*edges[active]
                consider(crossings,_project_points(crossings, prim))
        for point in endpoints:
            q = np.asarray(point)
            u = np.clip(np.einsum("ij,ij->i",q-xy,edges)/lengths,0,1)
            p = xy+u[:,None]*edges
            consider(p, np.broadcast_to(q, p.shape))
        if kind == "line":
            # A segment crossing a slot flat need not have a vertex inside.
            p, q = map(np.asarray,endpoints)
            v = q-p
            den = edges[:,0]*v[1] - edges[:,1]*v[0]
            ok = np.abs(den)>1e-14
            dx = p - xy[ok]
            t = (dx[:,0]*v[1]-dx[:,1]*v[0])/den[ok]
            u = (dx[:,0]*edges[ok,1]-dx[:,1]*edges[ok,0])/den[ok]
            m = (t>=0)&(t<=1)&(u>=0)&(u<=1)
            if m.any():
                pos = (xy[ok]+t[:,None]*edges[ok])[m][0]
                return 0.0, tuple(pos), tuple(pos)
    return best


def via_geometry_check(d: Derived, plan: WindingPlan, axes: dict,
                       decimate: int = 1) -> dict:
    """Polygon-based in-plane check of every via column against every coil
    rotation present in the stack.

    Each physical barrel and its plated annular land must sit inside
    both connected turns and clear every unrelated turn. Each rotated
    winding outline is also checked against the routed outer-leg slots;
    achieved copper setback and the design target are included in the result. With one winding per half
    that used to be automatic; with two secondaries sharing the top
    half it is the binding constraint, so it is checked here up front
    rather than only when the layer-check figure is drawn.

    Returns via-to-copper and copper-to-routed-slot distances in mm.
    Raises ValueError naming the offending turn on physical interference.
    """
    key = (d.r_in_win, d.r_out_win, d.half_slit, d.x_tab, d.y_tab_top, d.r_cap,
           d.r_fo, d.r_ri, d.via_drill_mm, d.vias_per_site, d.a_pcb, d.bd_pcb,
           d.dout_pcb, d.c_pcb, d.slot_radius_mm, decimate,
           tuple(sorted(axes.items())), tuple((w.name, w.turns) for w in plan.windings),
           plan.chirality)
    if key in _VIA_CHECK_CACHE:
        cached = _VIA_CHECK_CACHE[key]
        if isinstance(cached, str):
            raise ValueError(cached)
        return cached.copy()
    if len(_VIA_CHECK_CACHE) >= 128:
        _VIA_CHECK_CACHE.clear()
    from matplotlib.path import Path as _MplPath
    tv = via_pitch_deg(d)
    outline = build_outline(d)[::decimate]

    pcb = pcb_geometry(d, {"via_ring_r": via_ring_r(d)})
    edge_clearance, edge_at, edge_pair = np.inf, None, (None, None)
    full_outline = build_outline(d) if decimate != 1 else outline

    sites = []           # (winding, k, angle)
    rots = []            # (winding, turn, rotation)
    s_chi = plan.chi_sign          # v7.2: same sign as assemble_stack3d
    for w in plan.windings:
        ax = axes[w.name]
        n = w.turns
        for k in range(n + 1):
            sites.append((w.name, k, ax + s_chi * (2 * k - n) * tv))
        for j in range(1, n + 1):
            rots.append((w.name, j,
                         ax - 90.0 + s_chi * (2 * j - 1 - n) * tv))

    def _min_dist(px, py, xy):
        a = xy
        b = np.roll(xy, -1, axis=0)
        ab = b - a
        ap = np.column_stack([px - a[:, 0], py - a[:, 1]])
        t = np.clip(np.einsum("ij,ij->i", ap, ab)
                    / np.maximum(np.einsum("ij,ij->i", ab, ab), 1e-30),
                    0, 1)
        pr = a + ab * t[:, None]
        return float(np.min(np.hypot(px - pr[:, 0], py - pr[:, 1])))

    worst, at, npairs = np.inf, None, 0
    # v7.9.1: the same minimum, kept apart by what it separates. A land next
    # to another winding's turn is an isolation gap; next to another turn of
    # its own winding it is a spacing inside one net.
    apart = {"other": (np.inf, None), "same": (np.inf, None)}
    land = 0.175 if d.via_drill_mm is not None else 0.0
    route_clearance, route_at = np.inf, None
    for name, index, angle in sites:
        barrels = _site_barrels(d, angle)
        centers = np.asarray([(x,y) for x,y,_ in barrels])
        signed, _ = _point_slot_distance(pcb, centers)
        clearances = -signed - np.asarray([radius + land for _,_,radius in barrels])
        b = int(np.argmin(clearances))
        if clearances[b] <= 0:
            raise ValueError(f"{name} via {index}: annular land touches a routed core-leg slot.")
        if clearances[b] < route_clearance:
            route_clearance, route_at = float(clearances[b]), (name, index, b+1)
    try:
        for wn, j, rot in rots:
            xy = _rot2d(outline, rot)
            path = _MplPath(xy)
            full_xy = _rot2d(full_outline, rot) if decimate != 1 else xy
            inside = _slot_contains(pcb, full_xy)
            if inside.any():
                signed, _ = _point_slot_distance(pcb,full_xy[inside])
                raise ValueError(f"{wn} turn {j}: winding copper intersects a routed core-leg "
                                 f"slot by at least {max(signed):.3f} mm. Adjust the winding "
                                 "axis, termination geometry or turn count.")
            for side in (-1,1):
                gap, p, q = _polygon_route_distance(full_xy,pcb,side)
                if gap <= 1e-9:
                    raise ValueError(f"{wn} turn {j}: winding copper touches a routed core-leg slot.")
                if gap < edge_clearance:
                    edge_clearance, edge_at, edge_pair = gap, (wn,j), (p,q)
            for sw, k, ang in sites:
                member = sw == wn and k in (j - 1, j)
                for cx, cy, radius in _site_barrels(d, ang):
                    inside = path.contains_point((cx, cy))
                    gap = _min_dist(cx, cy, xy) - radius - land
                    if member:
                        if not inside or gap < -1e-9:
                            raise ValueError(
                                f"{wn} turn {j}: via pad at {ang:.2f} deg "
                                "extends beyond its winding landing area")
                        continue
                    npairs += 1
                    if inside or gap <= 0:
                        raise ValueError(
                            f"{sw} via {k} at {ang:.2f} deg overlaps {wn} "
                            f"turn {j}. Separate the winding axes, reduce "
                            "turns or reduce the via landing diameter.")
                    if gap < worst:
                        worst, at = gap, (sw, k, ang, wn, j)
                    kind = "same" if sw == wn else "other"
                    if gap < apart[kind][0]:
                        apart[kind] = (gap, (sw, k, ang, wn, j))
    except ValueError as exc:
        _VIA_CHECK_CACHE[key] = str(exc)
        raise
    spacing = 2.0 * d.half_slit                 # the copper-spacing input (cu2cu)
    finite = lambda v: None if not np.isfinite(v) else float(v)
    out = {"worst_clear_mm": (None if not np.isfinite(worst) else worst),
           "via_other_clear_mm": finite(apart["other"][0]), "via_other_at": apart["other"][1],
           "via_same_clear_mm": finite(apart["same"][0]), "via_same_at": apart["same"][1],
           "copper_spacing_mm": spacing,
           "via_other_ok": apart["other"][0] + 1e-9 >= spacing,
           "via_same_ok": apart["same"][0] + 1e-9 >= spacing,
           "at": at, "n_pairs": npairs, "via_slot_clearance_mm": route_clearance,
           "via_slot_at": route_at,
           "pcb_edge_clearance_mm": edge_clearance, "pcb_edge_at": edge_at,
           "pcb_edge_copper_xy": edge_pair[0], "pcb_edge_slot_xy": edge_pair[1],
           "pcb_edge_target_mm": d.dout_pcb / 2 - d.r_out_win,
           "pcb_edge_ok": edge_clearance + 1e-9 >= d.dout_pcb / 2 - d.r_out_win}
    _VIA_CHECK_CACHE[key] = out.copy()
    return out


@dataclass
class CoilPlacement:
    layer: int        # 0-based, top to bottom
    winding: str
    turn: int         # 1-based within its winding
    rot_deg: float    # CCW rotation of the canonical coil about +z
    z_mm: float       # true z of the layer (bottom layer = 0)


@dataclass
class ViaColumn:
    winding: str
    angle_deg: float  # position angle (standard math convention)
    z0_mm: float
    z1_mm: float
    kind: str         # "in" | "out" | "link"


def via_pitch_deg(d: Derived) -> float:
    """Angular offset of a via center from the coil slit axis (theta_v)."""
    return np.degrees(np.arctan2(d.half_slit + d.r_cap,
                                 d.y_tab_top - d.r_cap))


def assemble_stack3d(d: Derived, plan: WindingPlan, stack: Stackup):
    """Compute coil placements and via columns for the full stack.

    Returns (placements, vias, meta) where meta holds theta_v, layer
    pitch, via ring radius, via cylinder radius, the resolved region
    axes and the axis-fitting record. Raises ValueError if a via pad
    lands in a core leg slot, if two windings' chains collide, or if a
    barrel would cut foreign copper.
    """
    stack.validate(plan)
    h = stack.total_thickness_mm()
    if h > d.max_stack_mm + 1e-9:
        raise ValueError(
            "stack height %.3f mm exceeds the %.3f mm core-window budget; "
            "max %d layers at cu=%s, dielectric=%g mm" % (
                h, d.max_stack_mm,
                max_layers_fit(d, stack.cu_weight, stack.dielectric_mm),
                stack.cu_weight, stack.dielectric_mm))
    theta_v = via_pitch_deg(d)
    s_chi = plan.chi_sign                  # v7.2: +1 CW / -1 CCW
    n_layers = len(stack.layer_windings)   # v7.0: utilized incl. blanks
    pitch = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0 + stack.dielectric_mm
    z_of = lambda i: (n_layers - 1 - i) * pitch          # L1 on top
    tmap = stack.turns_map(plan)           # v7.0: per-layer turn numbers

    axes, axis_info = region_axes(d, plan)
    for role, sug in axis_info.items():
        if plan.axis_mode == "fit" and not sug["feasible"] and all(
                w.axis_deg is None for w in plan.of_role(role)):
            raise ValueError(
                "%s region cannot be laid out: %s" % (role, sug["reason"]))

    occurrences = {}
    for i, nm in enumerate(stack.layer_windings):
        occurrences.setdefault(nm, []).append(i)

    placements, vias = [], []
    for w in plan.windings:
        axis = axes[w.name]
        n = w.turns
        if 2 * winding_span_deg(d, n) > 180.0:
            raise ValueError(
                f"{w.name}: {n} turns span "
                f"{2 * winding_span_deg(d, n):.1f} deg of copper/vias, "
                f"exceeding the 180 deg {w.role} region; reduce turns or "
                f"via_area_dia")
        # Check interior sites too: a manual axis can place the
        # terminals on opposite sides of a slot while crossing the cutout.
        for k in range(n + 1):
            ang = axis + s_chi * (2 * k - n) * theta_v
            marg = pad_slot_margin_mm(d, ang)
            if marg < 0:
                lo = slot_margin_deg(d)
                n_max = int(np.floor(
                    (90.0 - lo) / theta_v))
                raise ValueError(
                    f"{w.name}: with the region axis at {axis:.2f} deg, "
                    f"via pad {k} at {ang:.2f} deg hangs "
                    f"{-marg:.2f} mm over the core leg slot (no PCB "
                    f"there). Board material on the via ring only exists "
                    f"between {lo:.2f} and {180 - lo:.2f} deg (and its "
                    f"mirror), which allows at most {n_max} turns about "
                    f"a centred axis. Move the axis, cut turns, or "
                    f"reduce via_area_dia.")
        lays = occurrences[w.name]
        # v7.0: turn per layer from Stackup.turns_map - explicit
        # layer_turns when given (any order, e.g. a 2Tx2p palindrome
        # 1,2,2,1), else the legacy rule (k-th occurrence top-to-bottom
        # is turn k // parallel + 1). Paralleled layers of one turn
        # share the same rotation and chain vias regardless of where
        # they sit in the stack.
        turn_of = [tmap[li] for li in lays]
        for li, j in zip(lays, turn_of):
            placements.append(CoilPlacement(
                li, w.name, j,
                axis - 90.0 + s_chi * (2 * j - 1 - n) * theta_v,
                z_of(li)))
        group = {j: [z_of(li) for li, jj in zip(lays, turn_of) if jj == j]
                 for j in range(1, n + 1)}
        for k in range(n + 1):
            ang = axis + s_chi * (2 * k - n) * theta_v
            if k == 0:
                kind, zz = "in", group[1]
            elif k == n:
                kind, zz = "out", group[n]
            else:
                kind, zz = "link", group[k] + group[k + 1]
            vias.append(ViaColumn(w.name, ang, min(zz), max(zz), kind))

    # inter-winding pad web (cheap analytic gate before the exact one)
    web_min = min_web_deg(d)
    for i, va in enumerate(vias):
        for vb in vias[i + 1:]:
            if va.winding == vb.winding:
                continue
            sep = abs((va.angle_deg - vb.angle_deg + 180.0) % 360.0 - 180.0)
            if sep < web_min - 1e-9:
                raise ValueError(
                    "%s via at %.2f deg and %s via at %.2f deg are only "
                    "%.2f deg apart; %.2f deg is needed to keep the "
                    "%.2f mm cu2cu web between their pads. Separate the "
                    "region axes (currently %s)."
                    % (va.winding, va.angle_deg, vb.winding, vb.angle_deg,
                       sep, web_min, 2 * d.half_slit,
                       ", ".join("%s=%.2f" % (n_, axes[n_])
                                 for n_ in sorted(axes))))
    chk = via_geometry_check(d, plan, axes)

    meta = {
        **_slot_info(d),
        "theta_v": theta_v,
        "chirality": plan.chirality,
        "layer_pitch": pitch,
        "via_ring_r": via_ring_r(d),
        "via_cyl_r": 0.85 * d.r_cap,       # slightly less than the via area
        "stack_top_z": z_of(0),
        "axes_deg": axes,
        "axis_info": axis_info,
        "axis_mode": plan.axis_mode,
        "via_clearance_mm": chk["worst_clear_mm"],
        "via_slot_clearance_mm": chk["via_slot_clearance_mm"],
        "via_slot_at": chk["via_slot_at"],
        "pcb_edge_clearance_mm": chk["pcb_edge_clearance_mm"],
        "pcb_edge_target_mm": chk["pcb_edge_target_mm"],
        "pcb_edge_ok": chk["pcb_edge_ok"],
        "pcb_edge_at": chk["pcb_edge_at"],
        "pcb_edge_copper_xy": chk["pcb_edge_copper_xy"],
        "pcb_edge_slot_xy": chk["pcb_edge_slot_xy"],
        "slot_free_arc_deg": (slot_margin_deg(d), 180.0 - slot_margin_deg(d)),
    }
    return placements, vias, meta


def layer_net_name(pl: "CoilPlacement") -> str:
    """Name of the copper object of one layer in the AEDT builds, and of
    its net when every layer is its own net: P1_t1_L02."""
    return "%s_t%d_L%02d" % (pl.winding, pl.turn, pl.layer + 1)


def via_barrel_spans(placements: list, vias: list, plan: WindingPlan,
                     stack: Stackup) -> list:
    """How each through via is shared out when every copper layer is its
    own conductor (v7.9, the one-net-per-layer capacitance model).

    A via site bonds the layers of the turn that ends there and of the turn
    that starts there. Its barrels run the full board height, so left whole
    they would join those layers. Each barrel is therefore cut between
    every two consecutive bonded layers: a gap of one dielectric thickness,
    centred between the facing copper faces, is left out. For layers that
    are next to each other that is the whole dielectric between them. The
    piece above the top cut runs to the top face of the board and the piece
    below the bottom cut to the bottom face.

    Returns, per via in the order of `vias`, a list of
    (placement, z_bottom_mm, z_top_mm) from the top of the board down. Each
    span contains the copper of its own layer.
    """
    t_cu = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0
    pitch = t_cu + stack.dielectric_mm
    board_top = (len(stack.layer_windings) - 1) * pitch + t_cu
    turns = {w.name: w.turns for w in plan.windings}
    site_of, out = {}, []
    for v in vias:
        k = site_of.get(v.winding, 0)           # site 0 is IN, site n is OUT
        site_of[v.winding] = k + 1
        bonded = sorted((pl for pl in placements
                         if pl.winding == v.winding and pl.turn in (k, k + 1)),
                        key=lambda pl: -pl.z_mm)
        if not bonded or not 0 <= k <= turns[v.winding]:
            raise ValueError("via site %d of %s bonds no layer" % (k, v.winding))
        if (abs(bonded[-1].z_mm - v.z0_mm) > 1e-9
                or abs(bonded[0].z_mm - v.z1_mm) > 1e-9):
            raise ValueError("via site %d of %s does not span its bonded layers"
                             % (k, v.winding))
        spans, top = [], board_top
        for upper, lower in zip(bonded, bonded[1:]):
            middle = 0.5 * (upper.z_mm + lower.z_mm + t_cu)
            spans.append((upper, middle + 0.5 * stack.dielectric_mm, top))
            top = middle - 0.5 * stack.dielectric_mm
        spans.append((bonded[-1], 0.0, top))
        out.append(spans)
    return out


def _rot2d(pts: np.ndarray, deg: float) -> np.ndarray:
    a = np.radians(deg)
    c, s_ = np.cos(a), np.sin(a)
    return pts @ np.array([[c, s_], [-s_, c]])


def render_stack3d_axes(ax3d, d: Derived, plan: WindingPlan, stack: Stackup,
                        z_exag: float = 15.0, outline: np.ndarray = None):
    """Isometric 3D view of the populated stack (matplotlib 3d axes).

    Copper z positions are exaggerated by `z_exag` for visibility (true
    thicknesses are stated in the title). All vias are drawn as THROUGH-HOLE
    columns spanning the full board; winding terminals are labeled. Shared by the GUI canvas and CLI/report use.
    """
    from matplotlib.colors import to_rgb
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    placements, vias, meta = assemble_stack3d(d, plan, stack)
    colors = winding_colors(plan)
    if outline is None:
        outline = build_outline(d)

    def add(collection):
        # v7.5.0: a collection mixing N-gon caps with quads is padded with
        # uninitialised vertices; matplotlib 3.11 autoscales on them and
        # raises. The limits are set explicitly below, so skip autoscaling.
        try:
            ax3d.add_collection3d(collection, autolim=False)
        except TypeError:                  # matplotlib < 3.9
            ax3d.add_collection3d(collection)

    pts = outline[::4]                                   # decimate for speed
    ze = z_exag
    pitch_e = meta["layer_pitch"] * ze

    # Coils are extruded to their true (z-exaggerated) copper thickness so
    # tab/via junctions read clearly at any viewing angle (flat polygons are
    # invisible edge-on and made connected pads look detached).
    t_cu_e = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0 * ze
    pts_c = pts[::2]                       # coarser for the side-wall quads
    for pl in sorted(placements, key=lambda p: p.z_mm):
        xy = _rot2d(pts_c, pl.rot_deg)
        z0 = pl.z_mm * ze
        z1 = z0 + t_cu_e
        top = list(zip(xy[:, 0], xy[:, 1], np.full(len(xy), z1)))
        bot = list(zip(xy[:, 0], xy[:, 1], np.full(len(xy), z0)))
        faces = [top, bot[::-1]]
        for a in range(len(xy) - 1):
            faces.append([bot[a], bot[a + 1], top[a + 1], top[a]])
        faces.append([bot[-1], bot[0], top[0], top[-1]])
        # Distinguish the horizontal foil face from its thin cut edges.
        rgb = np.asarray(to_rgb(colors[pl.winding]))
        edges = np.roll(xy, -1, axis=0) - xy
        lengths = np.maximum(np.hypot(edges[:, 0], edges[:, 1]), 1e-12)
        side_light = .75 + .17 * (edges[:, 1] - edges[:, 0]) / (1.42 * lengths)
        tones = np.vstack([rgb, .65 * rgb, side_light[:, None] * rgb])
        poly = Poly3DCollection(faces, facecolors=tones, edgecolors=tones,
                                linewidths=.15, antialiased=False)
        add(poly)

    # Draw the same barrel locations used by the fabrication and clearance
    # models. Collect the walls in z-slices so the 3-D painter can order
    # them against the foils as the user rotates the view.
    ring = np.linspace(0, 2 * np.pi, 19)
    unit_circle = np.column_stack((np.cos(ring), np.sin(ring)))
    top_e = meta["stack_top_z"] * ze
    z_top = top_e + t_cu_e
    z_cuts = sorted({0.0, z_top} | {pl.z_mm * ze for pl in placements}
                    | {pl.z_mm * ze + t_cu_e for pl in placements})
    for v in vias:
        barrels = _site_barrels(d, v.angle_deg)
        walls = [np.array([cx, cy]) + r * unit_circle for cx, cy, r in barrels]
        for za, zb in zip(z_cuts, z_cuts[1:]):
            faces = []
            for xy in walls:
                lower = np.column_stack((xy, np.full(len(xy), za)))
                upper = np.column_stack((xy, np.full(len(xy), zb)))
                faces.extend(np.stack((lower[:-1], lower[1:], upper[1:], upper[:-1]), axis=1))
            copper = np.array(to_rgb("#C18B5C"))
            light = .81 + .17 * np.cos(ring[:-1] + np.pi / 3)
            tones = np.tile(light[:, None] * copper, (len(walls), 1))
            add(Poly3DCollection(
                faces, facecolors=tones, edgecolors=tones, linewidths=.1,
                antialiased=False))
        for cx, cy, outer_r in barrels:
            # Indicate the opening on the board surface. The small display
            # offset keeps coplanar faces from hiding the bore or its land.
            plated = d.via_drill_mm is not None
            land_r = outer_r + 0.175 if plated else outer_r
            bore_r = outer_r - d.via_plating_um / 1000 if plated else 0
            for radius, offset, color in ((land_r, .003, "#D7A673"),
                                           (bore_r, .006, "#354449")):
                if radius <= 0:
                    continue
                xy = np.array([cx, cy]) + radius * unit_circle
                cap = np.column_stack((xy, np.full(len(xy), z_top + offset)))
                add(Poly3DCollection(
                    [cap], facecolor=color, edgecolor="none", linewidths=0))
        if v.kind != "link":
            a = np.radians(v.angle_deg)
            label_r = meta["via_ring_r"] + d.r_cap + 1
            ax3d.text(label_r * np.cos(a), label_r * np.sin(a),
                      z_top + 0.45 * pitch_e, f"{v.winding} {v.kind.upper()}",
                      fontsize=8, ha="center", color=colors[v.winding], weight="bold", zorder=1000,
                      bbox=dict(facecolor="white", alpha=.85, edgecolor="none", pad=.7))

    lim = d.y_tab_top * 1.18
    zmax = top_e + t_cu_e + 2.6 * pitch_e
    ax3d.set_xlim(-lim, lim); ax3d.set_ylim(-lim, lim)
    ax3d.set_zlim(-0.4 * pitch_e, zmax)
    ax3d.set_box_aspect((2 * lim, 2 * lim, zmax + 0.4 * pitch_e))
    for axis in (ax3d.xaxis, ax3d.yaxis, ax3d.zaxis):
        axis.set_pane_color((.96, .98, .98, 1.0))
    ax3d.tick_params(colors="#47616B", labelsize=8)
    ax3d.set_xlabel("x (mm)", color="#47616B"); ax3d.set_ylabel("y (mm)", color="#47616B")
    ax3d.set_zticks([])
    ax3d.view_init(elev=32, azim=-55)
    ax3d.set_title(
        f"Populated stack - {len(stack.layer_windings)} layers "
        f"({plan.total_layers} winding), "
        f"cu {stack.cu_weight}, diel {stack.dielectric_mm:g} mm "
        f"(z exaggerated x{z_exag:g})\n"
        f"via pitch {2 * via_pitch_deg(d):.2f} deg, via ring "
        f"r = {meta['via_ring_r']:.2f} mm", fontsize=9)


def render_layer_check_fig(fig, d: Derived, plan: WindingPlan,
                           stack: Stackup) -> dict:
    """Check each CAD via land against the full winding outline and plot it."""
    from matplotlib.patches import Circle
    placements, vias, meta = assemble_stack3d(d, plan, stack)
    check = via_geometry_check(d, plan, meta["axes_deg"], decimate=1)
    colors, outline = winding_colors(plan), build_outline(d)
    pcb = pcb_geometry(d, meta)
    slots = [_slot_outline(pcb, side) for side in (-1, 1)]
    limiting_name, limiting_turn = check["pcb_edge_at"]
    limiting_layers = [layer for layer in placements
                       if layer.winding == limiting_name and layer.turn == limiting_turn]
    copper_end = check["pcb_edge_copper_xy"]
    slot_end = check["pcb_edge_slot_xy"]
    marker = ("#A43F20" if not check["pcb_edge_ok"]
              else "#176B62")
    sites = {}
    for via in vias:
        sites.setdefault(via.winding, []).append(via)

    n = len(placements)
    aspect = fig.get_figwidth() / fig.get_figheight()
    # Choose the grid with the largest square panel for this figure.
    cols = max(range(1, n + 1), key=lambda c: (
        min(aspect / c, 1 / int(np.ceil(n / c))), -(c * int(np.ceil(n / c)) - n)))
    rows = int(np.ceil(n / cols))
    axes = fig.subplots(rows, cols, squeeze=False)
    lim = max(d.y_tab_top, pcb["slot_x_out"], pcb["slot_hy"]) * 1.10
    land = 0.175 if d.via_drill_mm is not None else 0.0
    for ax, layer in zip(axes.flat, sorted(placements, key=lambda item: item.layer)):
        xy = _rot2d(outline, layer.rot_deg)
        for slot in slots:
            ax.fill(slot[:, 0], slot[:, 1], facecolor="#E6EEEF",
                    edgecolor="#597C81", linewidth=.85, zorder=0)
        ax.fill(xy[:, 0], xy[:, 1], color=colors[layer.winding], alpha=.72)
        links = sites[layer.winding][layer.turn - 1:layer.turn + 1]
        for via in vias:
            bonded = via in links
            for x, y, barrel in _site_barrels(d, via.angle_deg):
                ax.add_patch(Circle((x, y), barrel + land, zorder=3,
                                    facecolor=colors[via.winding] if bonded else "none",
                                    edgecolor="#192D37", linewidth=.9,
                                    linestyle="-" if bonded else ":"))
                if bonded and d.via_drill_mm is not None:
                    ax.add_patch(Circle((x, y), barrel - d.via_plating_um / 1000,
                                        facecolor="white", edgecolor="none", zorder=4))
        label = f"L{layer.layer + 1}   {layer.winding} / T{layer.turn}   ({layer.rot_deg:.1f}°)"
        if layer in limiting_layers:
            ax.plot([copper_end[0], slot_end[0]], [copper_end[1], slot_end[1]],
                    color=marker, lw=1.6, zorder=5)
            ax.plot(*copper_end, marker="D", markersize=6, markerfacecolor="none",
                    markeredgecolor=marker, markeredgewidth=1.3, zorder=6)
            label += "  ·  min"
        ax.set_title(label, fontsize=9)
        compact_label = f"L{layer.layer + 1} {layer.winding} T{layer.turn}"
        ax.set_label(compact_label + (" ◆" if layer in limiting_layers else ""))
        ax.set_aspect("equal")
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.grid(True, lw=.3, alpha=.3)
        ax.tick_params(labelsize=7)
    for ax in list(axes.flat)[n:]:
        ax.set_visible(False)
    spacing = check["copper_spacing_mm"]

    def land_note(kind, label):
        gap = check["via_%s_clear_mm" % kind]
        if gap is None:
            return None
        sw, k, _, wn, j = check["via_%s_at" % kind]
        return ("Via land to %s: %.3f mm (%s via %d beside %s turn %d), %s the %.3f mm "
                "copper spacing." % (label, gap, sw, k, wn, j,
                                     "meets" if check["via_%s_ok" % kind] else "below", spacing))
    land_notes = [note for note in (land_note("other", "another winding"),
                                    land_note("same", "another turn of its own winding"))
                  if note]
    minimum = ("\n".join(land_notes) if land_notes else
               "No via land passes copper it is not bonded to.")
    edge = check["pcb_edge_clearance_mm"]
    target = check["pcb_edge_target_mm"]
    winding, turn = check["pcb_edge_at"]
    edge_note = (f"Minimum copper-to-cut-out clearance: {edge:.3f} mm at "
                 f"{winding} T{turn}; nominal setback {target:.3f} mm.")
    if not check["pcb_edge_ok"]:
        edge_note += " The rotated winding falls below the setback target."
    fit = d.core_fit_clearance_mm
    fit_target = d.core_fit_target_mm
    opening = "" if d.c_pcb is None else f", leg opening {d.c_pcb:.3f} mm"
    fit_note = (f"MMC core to cut-out: {fit:.4f} mm at the {d.core_fit_at}; target {fit_target:.4f} mm. "
                f"Cut-out height {d.bd_pcb:.3f} mm, corner radius {d.slot_radius_mm:.2f} mm "
                f"({d.slot_radius_basis}){opening}.")
    if d.core_fit_routed_mm is not None:
        # v7.10.1: what a cutter of the corner radius leaves at the flat-to-arc junction
        fit_note += (f"\nAs routed with an R{d.slot_radius_mm:.2f} cutter the junction of leg-tip flat "
                     f"and window arc keeps a fillet: {d.core_fit_routed_mm:.4f} mm at the "
                     f"{d.core_fit_routed_at}.")
    fig.suptitle("Diamonds mark the minimum copper setback; shaded outlines are the outer-leg cut-outs.\n"
                 + minimum + "\n" + edge_note + "\n" + fit_note, fontsize=9)
    fig.subplots_adjust(top=.82 if d.core_fit_routed_mm is None else .79)
    return dict(check, layers=n, barrels_per_site=(d.vias_per_site if land else 1),
                minimum_layers=tuple(sorted(pl.layer + 1 for pl in limiting_layers)),
                slot_height_mm=d.bd_pcb, slot_radius_mm=d.slot_radius_mm,
                slot_radius_basis=d.slot_radius_basis, leg_opening_mm=d.c_pcb,
                core_fit_clearance_mm=fit, core_fit_target_mm=fit_target,
                core_fit_ok=d.core_fit_ok, core_fit_at=d.core_fit_at,
                core_fit_core_xy=d.core_fit_core_xy,
                core_fit_slot_xy=d.core_fit_slot_xy,
                core_fit_routed_mm=d.core_fit_routed_mm,
                core_fit_routed_at=d.core_fit_routed_at)


# ------------------------------------------------------------------------------
# 8. CAD / FEA EXPORT (DXF for AutoCAD, AEDT script for Ansys Maxwell)
# ------------------------------------------------------------------------------

# approximate ACI colors for DXF matching the winding palette
_PRI_ACI = [1, 30, 6, 32]     # red, orange, magenta, brown-ish
_SEC_ACI = [5, 3, 4, 2]       # blue, green, cyan, yellow-ish


def pcb_geometry(d: Derived, meta: dict, pcb_margin: float = 1.5) -> dict:
    """PCB body geometry for exports.

    Internal features from the user-entered PCB parameters:
      - central hole dia = din_pcb (pole clearance)
      - outer-leg cut-outs: |y| <= bd_pcb/2, from the dout_pcb tongue arc
        (and, where the core lists a leg opening, the neck flat at
        x = +/- c_pcb/2) out to x = +/- a_pcb/2, with slot_radius_mm on the
        eight right-angle corners
    External: square board extending `pcb_margin` beyond the via columns.
    """
    if not np.isfinite(pcb_margin) or pcb_margin < 0:
        raise ValueError("PCB margin must be finite and at least zero")
    half = max(meta["via_ring_r"] + d.r_cap, d.a_pcb / 2) + pcb_margin
    if half <= d.a_pcb / 2:
        raise ValueError("Increase PCB margin so the leg cutouts lie inside the board edge")
    g = {"half": half, "hole_r": d.din_pcb/2, **_route_frame(d)}
    g.update(_slot_info(d))
    g["slot_x_in"] = _slot_top(g)[0]
    if d.bd_pcb/2 >= half:
        raise ValueError("Increase the PCB margin so the lateral slot face stays inside the board.")
    return g


def _route_frame(d):
    frame = {"slot_hy": d.bd_pcb/2, "slot_x_out": d.a_pcb/2,
             "tongue_r": d.dout_pcb/2, "slot_radius_mm": d.slot_radius_mm}
    if d.c_pcb is not None:
        frame["slot_x_neck"] = d.c_pcb/2
    return frame


def _slot_info(d):
    return {"slot_radius_mm": d.slot_radius_mm, "slot_radius_basis": d.slot_radius_basis,
            "slot_height_mm": d.bd_pcb, "leg_opening_mm": d.c_pcb,
            "core_fit_clearance_mm": d.core_fit_clearance_mm, "core_fit_target_mm": d.core_fit_target_mm,
            "core_fit_at": d.core_fit_at, "core_fit_ok": d.core_fit_ok,
            "core_fit_core_xy": d.core_fit_core_xy, "core_fit_slot_xy": d.core_fit_slot_xy,
            "core_fit_routed_mm": d.core_fit_routed_mm, "core_fit_routed_at": d.core_fit_routed_at}


def _slot_shape(g):
    """Resolve the leg-side profile shared by the board cut-out and the ferrite leg.

    Frame keys: slot_hy (half height), slot_x_out (outside face), tongue_r
    (window-arc radius), slot_radius_mm (outside-corner radius),
    slot_radius_tip (leg-tip corner radius; defaults to slot_radius_mm),
    slot_x_neck (leg-tip flat at this x; absent = none) and slot_junction_r
    (rounding where the flat meets the arc; only the pad-offset frame of
    _rounded_slot_limit sets it).

    Two shapes result:
      "flat" - long side, tip corner, then a flat at x = xn down to the
               window arc. The flat-to-arc junction (about 150 deg) is left
               sharp, as on the makers' cut-out drawings; a router leaves at
               most 0.035 x its radius there.
      "arc"  - no flat: the tip corner is tangent to the window arc. Also
               the result when a flat is shorter than the tip radius, because
               a corner of that radius can no longer touch the flat.
    """
    ro = g.get("slot_radius_mm") or 0.0
    rt = g.get("slot_radius_tip")
    rt = ro if rt is None else rt
    h, R, xo = g["slot_hy"], g["tongue_r"], g["slot_x_out"]
    xn = g.get("slot_x_neck")
    rj = g.get("slot_junction_r") or 0.0
    if not (h > 0 and R > 0 and 0 <= rt <= h and 0 <= ro <= h):
        raise ValueError("Slot height and radius leave no valid corner; reduce the radius or slot height.")
    if xo <= R:
        raise ValueError("Slot throat has zero or negative width; increase the outer span or reduce the tongue radius.")
    yc = h - rt
    if xn is not None:
        jx = xn + rj
        if not 0 < jx < R + rj:
            raise ValueError("The leg opening must be positive and smaller than the window diameter.")
        yj = float(np.sqrt((R + rj - jx) * (R + rj + jx)))
        if yj < yc - 1e-12:
            if xn + rt > xo - ro + 1e-10:
                raise ValueError("The cut-out corners overlap along the long side. Reduce the corner radius.")
            return {"kind": "flat", "h": h, "xo": xo, "R": R, "ro": ro, "rt": rt,
                    "xc": xn + rt, "yc": yc, "a": float(np.arctan2(yj, jx)),
                    "xn": xn, "jx": jx, "yj": yj, "rj": rj}
    if not yc < R + rt:
        raise ValueError("Slot height and radius leave no valid tangent arc; reduce the radius or slot height.")
    xc = float(np.sqrt((R + rt - yc) * (R + rt + yc)))
    if xc > xo - ro + 1e-10:
        raise ValueError("The slot fillets overlap along the straight face. Reduce the finished corner radius.")
    return {"kind": "arc", "h": h, "xo": xo, "R": R, "ro": ro, "rt": rt,
            "xc": xc, "yc": yc, "a": float(np.arctan2(yc, xc))}


def _slot_top(g):
    """Inner end of the long side, tip-corner center height and the window-arc end angle."""
    shape = _slot_shape(g)
    return shape["xc"], shape["yc"], shape["a"]


def _profile_runs(g):
    """Right-hand profile in boundary order: (face, 'line', p, q) or (face, 'arc', center, r, start, sweep)."""
    s = _slot_shape(g)
    h, xo, R, ro, rt, xc, yc, a = (s[k] for k in ("h", "xo", "R", "ro", "rt", "xc", "yc", "a"))
    yo = h - ro
    runs = [("outer face", "line", (xo, -yo), (xo, yo)),
            ("outer corner", "arc", (xo-ro, yo), ro, 0., np.pi/2),
            ("long side", "line", (xo-ro, h), (xc, h))]
    if s["kind"] == "flat":
        xn, jx, yj, rj = s["xn"], s["jx"], s["yj"], s["rj"]
        runs += [("leg-tip corner", "arc", (xc, yc), rt, np.pi/2, np.pi/2),
                 ("leg tip", "line", (xn, yc), (xn, yj)),
                 ("leg tip", "arc", (jx, yj), rj, np.pi, a),
                 ("window arc", "arc", (0., 0.), R, a, -2*a),
                 ("leg tip", "arc", (jx, -yj), rj, np.pi-a, a),
                 ("leg tip", "line", (xn, -yj), (xn, -yc)),
                 ("leg-tip corner", "arc", (xc, -yc), rt, np.pi, np.pi/2)]
    else:
        runs += [("leg-tip corner", "arc", (xc, yc), rt, np.pi/2, np.pi/2+a),
                 ("window arc", "arc", (0., 0.), R, a, -2*a),
                 ("leg-tip corner", "arc", (xc, -yc), rt, np.pi-a, np.pi/2+a)]
    runs += [("long side", "line", (xc, -h), (xo-ro, -h)),
             ("outer corner", "arc", (xo-ro, -yo), ro, -np.pi/2, np.pi/2)]
    return runs


def _route_primitives(g, side=1):
    """Ordered line endpoints or circular center, radius, start and signed sweep."""
    if side not in (-1, 1):
        raise ValueError("slot side must be +1 or -1")
    mirrored = []
    for _face, kind, *data in _profile_runs(g):
        if kind == "line":
            p, q = data
            if p != q:
                mirrored.append((kind, (side*p[0],p[1]), (side*q[0],q[1])))
        elif data[1] > 0 and abs(data[3]) > 1e-15:
            (x,y), rad, t, sweep = data
            mirrored.append((kind, (side*x,y), rad, t if side == 1 else np.pi-t, side*sweep))
    return mirrored


def _circle_point(center, radius, angle):
    return (center[0] + radius * np.cos(angle), center[1] + radius * np.sin(angle))


def _slot_segments(g: dict, sgn: int) -> list:
    """Native CAD boundary: ('line', start, end) or ('arc', start, through, end)."""
    segments = []
    for kind, *data in _route_primitives(g, sgn):
        if kind == "line":
            segments.append((kind, *data))
        else:
            c, r, a, sweep = data
            segments.append((kind, *(_circle_point(c,r,a+k*sweep) for k in (0,.5,1))))
    return segments


def _slot_outline(g: dict, sgn: int, n_arc: int = 60, *, max_sagitta_mm: float = None) -> np.ndarray:
    """Tessellate the native contour. Unrounded legacy previews retain their sample points."""
    plain = not (g.get("slot_radius_mm") or g.get("slot_radius_tip")
                 or g.get("slot_x_neck") is not None)
    if max_sagitta_mm is None and plain:
        hy, xo, R = g["slot_hy"], g["slot_x_out"], g["tongue_r"]
        angle = np.arcsin(hy/R)
        theta = np.linspace(-angle, angle, n_arc)[::-1]
        return np.vstack(([[sgn*xo,-hy],[sgn*xo,hy]],
                          np.column_stack((sgn*R*np.cos(theta), R*np.sin(theta)))))
    if max_sagitta_mm is None:
        max_sagitta_mm = 0.0005
    if not np.isfinite(max_sagitta_mm) or max_sagitta_mm <= 0:
        raise ValueError("Maximum chord deviation must be positive.")
    points = []
    for kind, *data in _route_primitives(g, sgn):
        if kind == "line":
            points.append(data[0])
        else:
            c, r, a, sweep = data
            step = 4*np.arcsin(np.sqrt(min(max_sagitta_mm/(2*r), .5)))
            count = max(1, int(np.ceil(abs(sweep)/step)))
            if c == (0.,0.):
                count = max(count, n_arc-1)
            points.extend(_circle_point(c,r,t) for t in np.linspace(a, a+sweep, count, endpoint=False))
    return np.asarray(points)


def _slot_contains(g, xy):
    """Containment of points in either ideal routed opening."""
    x, y = np.abs(xy).T
    s = _slot_shape(g)
    h, xo, R, ro, rt, xc, yc, a = (s[k] for k in ("h", "xo", "R", "ro", "rt", "xc", "yc", "a"))
    dx = np.sqrt(np.maximum(0., rt*rt-(y-yc)**2))
    tongue = np.sqrt(np.maximum(0., R*R-y*y))
    if s["kind"] == "flat":
        xn, jx, yj, rj = s["xn"], s["jx"], s["yj"], s["rj"]
        junction = jx - np.sqrt(np.maximum(0., rj*rj-(y-yj)**2))
        left = np.where(y > yc, xc-dx,
                        np.where(y > yj, xn, np.where(y > R*np.sin(a), junction, tongue)))
    else:
        left = np.where(y > R*np.sin(a), xc-dx, tongue)
    yo = h - ro
    right = np.where(y > yo, xo-ro+np.sqrt(np.maximum(0., ro*ro-(y-yo)**2)), xo)
    return (y <= h) & (x >= left) & (x <= right)


def _project_points(points, primitive):
    """Closest point on one finite line or directed circular arc for each input."""
    kind, start, *data = primitive
    base = np.asarray(start)
    delta = points - base
    if kind == "line":
        v = np.asarray(data[0])-base
        u = np.clip(delta @ v / np.dot(v,v), 0., 1.)
        return base + u[:,None]*v
    r, a, sweep = data
    theta = np.arctan2(delta[:,1], delta[:,0])
    inside = ((np.sign(sweep)*(theta-a)) % (2*np.pi)) <= abs(sweep) + 1e-12
    p, q = np.asarray(_circle_point(base,r,a)), np.asarray(_circle_point(base,r,a+sweep))
    nearest_end = np.where(((points-p)**2).sum(axis=1)[:,None] <= ((points-q)**2).sum(axis=1)[:,None], p, q)
    radials = base + r*np.column_stack((np.cos(theta), np.sin(theta)))
    return np.where(inside[:,None], radials, nearest_end)


def _point_slot_distance(g, points):
    """Signed distance (positive inside opening) with nearest slot XY coordinates."""
    points = np.asarray(points, dtype=float)
    positive_side = points.copy()
    positive_side[:,0] = np.abs(positive_side[:,0])
    distances = np.full(len(points), np.inf)
    nearest = np.empty_like(points)
    for primitive in _route_primitives(g):
        proj = _project_points(positive_side, primitive)
        dst = np.hypot(*(positive_side-proj).T)
        better = dst < distances
        nearest[better] = proj[better]
        distances[better] = dst[better]
    nearest[:,0] *= np.where(points[:,0] < 0., -1., 1.)
    return np.where(_slot_contains(g, points), distances, -distances), nearest


# Smallest inside-corner radius the automatic cut-out radius is allowed to
# ask for: what a 0.5 mm router bit leaves. Fabricators' standard bits are
# larger (0.8 mm and up), so a tighter corner is something to enter on
# purpose, never a default.
ROUTED_CORNER_MIN_MM = 0.25


def cutout_corner_radius(core: CoreDims, m: Margins) -> tuple:
    """Corner radius of the outer-leg cut-outs (mm) and where it came from.

    An entered Margins.slot_radius_mm is used as it is. Left at None, the
    radius is the maker's recommended cut-out radius when the datasheet has
    a cut-out drawing (ER23/3.6/13 and ER18/3.2/10: R0.6 max for R0.8
    ferrite), otherwise the smaller of the core's two corner radii minus
    0.2 mm - the same step. Where that step would ask for a corner tighter
    than ROUTED_CORNER_MIN_MM the radius is held there instead, or at the
    ferrite radius itself when that is smaller still (a sharp-cornered core
    gets a sharp cut-out). Either way the result never exceeds the ferrite
    radius, so the faces, not the corners, set the core-to-board clearance.
    """
    if m.slot_radius_mm is not None:
        return float(m.slot_radius_mm), "entered"
    if core.cutout_radius_rec is not None:
        return float(core.cutout_radius_rec), "datasheet cut-out"
    ferrite = max(min(core.r_outer, core.r_tip), 0.0)
    step, floor = ferrite - 0.2, min(ferrite, ROUTED_CORNER_MIN_MM)
    if step >= floor:
        return round(step, 6), "core radius - 0.2 mm"
    return round(floor, 6), "router minimum" if ferrite > floor else "core radius"


@lru_cache(maxsize=64)
def _profile_samples(frame_items):
    """Dense boundary samples of a right-hand profile and the face each lies on."""
    points, faces = [], []
    for face, kind, start, *data in _profile_runs(dict(frame_items)):
        if kind == "line":
            p, q = np.asarray(start, dtype=float), np.asarray(data[0], dtype=float)
            count = max(2, int(np.ceil(np.hypot(*(q-p))/0.02)) + 1)
            run = p + np.linspace(0., 1., count)[:,None]*(q-p)
        else:
            r, angle, sweep = data
            if r <= 0 or abs(sweep) < 1e-15:
                continue
            # Interior points only: an arc's end points are tangent points
            # that belong to the neighbouring face as much as to the corner.
            count = max(3, int(np.ceil(abs(sweep)/np.radians(0.25))) + 1)
            t = angle + np.linspace(0., 1., count)[1:-1]*sweep
            run = np.column_stack((start[0]+r*np.cos(t), start[1]+r*np.sin(t)))
        points.append(run)
        faces.extend([face]*len(run))
    return np.vstack(points), tuple(faces)


_FIT_FACE_ORDER = ("leg-tip corner", "outer corner", "long side", "leg tip",
                   "window arc", "outer face")


def _core_fit_routed(core, margins, frame, drawn_fit):
    """The core fit with the cut-out as a router leaves it (v7.10.1).

    The outline that is drawn and exported keeps the junction of the
    leg-tip flat and the window arc sharp, as the makers' cut-out drawings
    do. It is an inside corner of the board (about 150 deg in the opening),
    and a cutter cannot make one: it leaves a fillet of its own radius,
    which stands 0.035 x that radius into the opening, toward the ferrite.
    On the ER23 with the R0.6 of its datasheet cut-out the 0.075 mm of the
    drawn fit is 0.0595 mm there; with the margins brought down to 0.020 mm
    (diametral) the drawn outline still clears the ferrite by 0.010 mm and
    the routed one does not, by 0.007 mm.

    The cutter is taken at the cut-out corner radius: the largest that can
    make the corners, and so the worst case at the junction. Returns
    (clearance, face) or None when the cut-out has no such junction (no
    leg-tip flat, or sharp corners). Raises where the routed board would
    stand in the ferrite at maximum material; the drawn fit and its target
    are judged as before.
    """
    radius = frame.get("slot_radius_mm") or 0.0
    if radius <= 0 or _slot_shape(frame)["kind"] != "flat":
        return None
    routed = dict(frame, slot_junction_r=radius)
    if _slot_shape(routed)["kind"] != "flat":
        return None                    # a flat too short for this cutter to touch
    fit, _target, at, _core_xy, _slot_xy = _core_fit(core, margins, routed, allow_negative=True)
    if fit < -1e-8:
        raise ValueError(
            "Routed with a cutter of the cut-out corner radius (R%.2f mm), the board keeps a "
            "fillet where the leg-tip flat meets the window arc, and at maximum material the "
            "ferrite stands %.4f mm inside it (%s). The outline as drawn clears the ferrite by "
            "%.4f mm. Increase the cut-out margins, or reduce the cut-out corner radius for a "
            "smaller cutter." % (radius, -fit, at, drawn_fit))
    return max(fit, 0.0), at


def _core_fit(core, margins, frame, allow_negative=False):
    """Smallest distance from the MMC ferrite leg to the board cut-out.

    Both outlines are the real ones: the ferrite with its leg-tip flat and
    datasheet corner radii, the cut-out with its own corner radius. With
    faces offset by t, the gap at a right-angle corner is

        sqrt(2)*t + (sqrt(2) - 1)*(r_core - r_cutout),

    so any cut-out radius up to r_core + t leaves the corner at least as
    open as the faces. That is why a routed corner no longer needs added
    slot height (v7.4-v7.5 "maintain fit" grew the slot to clear a ferrite
    modelled with sharp corners).
    Returns (fit, target, face, core_xy, slot_xy); raises on interference
    (allow_negative=True returns a negative fit instead, for a caller that
    words its own message).
    """
    h, R, xo = core.bd/2, core.dout/2, core.a/2
    if not (0 < h < R < xo):
        raise ValueError("MMC outer leg requires half depth < window radius < half width.")
    used = [margins.pcb2core_bd, margins.pcb2core_dout, margins.pcb2core_a]
    if core.c is not None:
        used.append(margins.pcb2core_c)
    target = min(used)/2
    samples, faces = _profile_samples(tuple(sorted(core_leg_frame(core).items())))
    signed, slot_points = _point_slot_distance(frame, samples)
    i = int(np.argmin(signed))
    fit = float(signed[i])
    # Parallel faces and concentric arcs tie along their whole length.
    # Report a corner first, then the middle of the first tied face.
    tied = np.flatnonzero(signed <= fit + 1e-9)
    for face in _FIT_FACE_ORDER:
        members = [k for k in tied if faces[k] == face]
        if members:
            i = int(members[len(members)//2])
            break
    if fit < -1e-8 and not allow_negative:
        raise ValueError(f"The board cut-out intersects the MMC ferrite at the {faces[i]} by "
                         f"{-fit:.3f} mm. Increase the cut-out margins or reduce the "
                         "cut-out corner radius.")
    return (fit if allow_negative else max(fit,0.), target, faces[i], tuple(map(float, samples[i])),
            tuple(map(float, slot_points[i])))


def _validate_outline_step(decimate: int) -> None:
    if not isinstance(decimate, (int, np.integer)) or decimate < 1:
        raise ValueError("Outline sampling step must be a positive integer")


def _export_outline(d: Derived, decimate: int, *, max_sagitta_mm: float = 0.001) -> np.ndarray:
    """Polygon vertices with implicit closure, retaining joins and the sagitta bound."""
    _validate_outline_step(decimate)
    return _sample_winding(d, max_sagitta_mm, min(decimate, 8))[:-1]


def validate_export_names(plan: WindingPlan) -> None:
    """Check names used verbatim as object, net and SPICE identifiers.

    Analysis-only callers can still use display names. Keep this check before
    any output is created, including when an export builds several files.
    """
    seen = set()
    for winding in plan.windings:
        name = winding.name
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name):
            raise ValueError("Export winding names must start with an ASCII letter and "
                             "contain only letters, digits and underscores (e.g. P1, S_aux).")
        if name.lower() in seen:
            raise ValueError("Export winding names must be distinct ignoring case.")
        seen.add(name.lower())


def _check_aedt_label(label, item):
    if not isinstance(label, str) or not label.strip() or any(
            ch in "\"'\\" or not ch.isprintable() for ch in label):
        raise ValueError(f"The {item} name must be printable and free of quotes and backslashes.")


def export_dxf(path: str, d: Derived, plan: WindingPlan, stack: Stackup,
               pcb_margin: float = 1.5, decimate: int = 2) -> str:
    """Write an AutoCAD-compatible R12 ASCII DXF of the full winding set.

    Each copper layer ("L01_P1", ...) has a closed polyline with native
    circular arcs. Via circles use "VIA_<w>", "VIA_AREA_<w>" and "DRILL".
    "PCB_OUTLINE" holds the board edge, central hole and leg slots. All
    coordinates are in millimeters in plan view. The legacy decimate
    parameter remains accepted and has no effect on the analytic curves.
    """
    validate_export_names(plan)
    placements, vias, meta = assemble_stack3d(d, plan, stack)
    g = pcb_geometry(d, meta, pcb_margin)
    _validate_outline_step(decimate)  # compatibility option; circular copper arcs are exact
    Rv, rc = meta["via_ring_r"], meta["via_cyl_r"]

    aci = {}
    ip = isec = 0
    for w in plan.windings:
        if w.role == "primary":
            aci[w.name] = _PRI_ACI[ip % len(_PRI_ACI)]; ip += 1
        else:
            aci[w.name] = _SEC_ACI[isec % len(_SEC_ACI)]; isec += 1

    layers = []
    for pl in sorted(placements, key=lambda q: q.layer):
        layers.append(("L%02d_%s" % (pl.layer + 1, pl.winding),
                       aci[pl.winding]))
    for w in plan.windings:
        layers.append(("VIA_%s" % w.name, aci[w.name]))
        layers.append(("VIA_AREA_%s" % w.name, 8))
    layers.append(("DRILL", 1))
    layers.append(("PCB_OUTLINE", 7))

    def pline(f, layer, pts, closed=True):
        f.write("0\nPOLYLINE\n8\n%s\n66\n1\n70\n%d\n" % (layer, 1 if closed else 0))
        for x, y in pts:
            f.write("0\nVERTEX\n8\n%s\n10\n%.6f\n20\n%.6f\n30\n0.0\n"
                    % (layer, x, y))
        f.write("0\nSEQEND\n")

    def curved_polyline(f, layer, segments):
        # R12 uses the signed bulge at a vertex for the following arc.
        # Its value is tan(sweep/4); the angle between the two chords
        # through any intermediate arc point is half the signed sweep.
        f.write("0\nPOLYLINE\n8\n%s\n66\n1\n70\n1\n" % layer)
        for kind, start, *points in segments:
            f.write("0\nVERTEX\n8\n%s\n10\n%.9f\n20\n%.9f\n30\n0.0\n"
                    % (layer, start[0], start[1]))
            if kind == "arc":
                mid, end = points
                ux, uy = mid[0] - start[0], mid[1] - start[1]
                vx, vy = end[0] - mid[0], end[1] - mid[1]
                half_sweep = np.arctan2(ux * vy - uy * vx, ux * vx + uy * vy)
                f.write("42\n%.12g\n" % np.tan(half_sweep / 2))
        f.write("0\nSEQEND\n")

    def circle(f, layer, cx, cy, r):
        f.write("0\nCIRCLE\n8\n%s\n10\n%.6f\n20\n%.6f\n30\n0.0\n40\n%.6f\n"
                % (layer, cx, cy, r))

    with open(path, "w", encoding="utf-8") as f:
        f.write("999\nplanar_magnetics_toolkit v%s - winding sense "
                "(chirality): %s\n" % (__version__, meta["chirality"]))
        f.write("0\nSECTION\n2\nHEADER\n9\n$ACADVER\n1\nAC1009\n0\nENDSEC\n")
        f.write("0\nSECTION\n2\nTABLES\n")
        f.write("0\nTABLE\n2\nLTYPE\n70\n1\n0\nLTYPE\n2\nCONTINUOUS\n70\n64\n"
                "3\nSolid line\n72\n65\n73\n0\n40\n0.0\n0\nENDTAB\n")
        f.write("0\nTABLE\n2\nLAYER\n70\n%d\n" % len(layers))
        for name, color in layers:
            f.write("0\nLAYER\n2\n%s\n70\n64\n62\n%d\n6\nCONTINUOUS\n"
                    % (name, color))
        f.write("0\nENDTAB\n0\nENDSEC\n")
        f.write("0\nSECTION\n2\nENTITIES\n")
        for pl in sorted(placements, key=lambda q: q.layer):
            layer = "L%02d_%s" % (pl.layer + 1, pl.winding)
            curved_polyline(f, layer, winding_segments(d, pl.rot_deg))
        for v in vias:
            cx = Rv * np.cos(np.radians(v.angle_deg))
            cy = Rv * np.sin(np.radians(v.angle_deg))
            circle(f, "VIA_AREA_%s" % v.winding, cx, cy, d.r_cap)
            if d.via_drill_mm is None:       # pre-v6 solid model
                circle(f, "VIA_%s" % v.winding, cx, cy, rc)
                continue
            # v6 real vias: one finished-hole circle per barrel on the
            # winding layer, plus the DRILL layer at tool size
            th = np.radians(v.angle_deg)
            tx, ty = -np.sin(th), np.cos(th)
            rx, ry = np.cos(th), np.sin(th)
            for ot, orr in via_cluster_offsets(d):
                bx = cx + ot * tx + orr * rx
                by = cy + ot * ty + orr * ry
                circle(f, "VIA_%s" % v.winding, bx, by,
                       d.via_drill_mm / 2 - d.via_plating_um / 1000.0)
                circle(f, "DRILL", bx, by, d.via_drill_mm / 2)
        h = g["half"]
        pline(f, "PCB_OUTLINE",
              [(-h, -h), (h, -h), (h, h), (-h, h)])
        circle(f, "PCB_OUTLINE", 0.0, 0.0, g["hole_r"])
        for side in (+1, -1):
            curved_polyline(f, "PCB_OUTLINE", _slot_segments(g, side))
        f.write("0\nENDSEC\n0\nEOF\n")
    return path


def kicad_stack_note(n_layers: int) -> str:
    """Physical vs declared copper layers for editor and fabrication review."""
    if n_layers == 1:
        return ("Single copper layer modeled on F.Cu. KiCad also declares B.Cu. "
                "Specify the physical substrate and omit the placeholder B.Cu artwork for a single-sided build.")
    if n_layers % 2:
        return ("%d physical copper layers. KiCad also declares placeholder In%d.Cu. "
                "Exclude that layer from manufacturing plots and confirm the physical stackup."
                % (n_layers, n_layers - 1))
    return ""


def kicad_design_rules(d: Derived, plan: WindingPlan, stack: Stackup,
                       pcb_margin: float = 1.5, test_points: bool = False) -> dict:
    """The board-setup rule a KiCad zone refill needs to leave this artwork
    as drawn (v7.10.1).

    KiCad keeps filled copper back from Edge.Cuts by the project's
    copper-to-edge clearance, 0.5 mm in a project without settings of its
    own. This artwork stands closer to its cut-outs than that (0.3 mm
    with the default margins), so a refill under the default pulled every
    winding back: 4.09 % of the copper area on the three run-guide boards
    in the independent audit of v7.10.0. The rule is set 0.01 mm under the
    smallest copper-to-edge distance of the artwork, so that the copper as
    drawn passes and nothing is taken off it.

    Returns {"min_copper_edge_clearance_mm", "as_drawn_mm": the smallest
    distance, "at": which pair it is, "distances_mm": every pair measured}.
    """
    if test_points:
        raise ValueError("The separate KiCad test board was removed in 7.12.0. "
                         "Use the device board and its original winding terminal clusters.")
    _placements, _vias, meta = assemble_stack3d(d, plan, stack)
    g = pcb_geometry(d, meta, pcb_margin)
    check = via_geometry_check(d, plan, meta["axes_deg"], decimate=1)
    land = 0.175 if d.via_drill_mm is not None else 0.0
    reach = max(d.r_out_win, meta["via_ring_r"] + d.r_cap + land)
    found = {"winding copper to a leg cut-out": check["pcb_edge_clearance_mm"],
             "via land to a leg cut-out": check["via_slot_clearance_mm"],
             "winding copper to the centre hole": d.r_in_win - g["hole_r"],
             "copper to the board outline": g["half"] - reach}
    found = {k: float(v) for k, v in found.items() if v is not None and np.isfinite(v)}
    at = min(found, key=found.get)
    rule = max(0.01, np.floor((found[at] - 0.01) * 1000.0 + 1e-9) / 1000.0)
    return {"min_copper_edge_clearance_mm": float(rule), "as_drawn_mm": found[at], "at": at,
            "distances_mm": found}


def write_kicad_project(board_path: str, rules: dict, overwrite: bool = False) -> dict:
    """Write <board>.kicad_pro beside a board file, holding the rule of
    kicad_design_rules() and nothing else; KiCad fills in every other
    setting with its defaults. A project file that is already there is the
    user's and is left alone unless overwrite is set.
    Returns {"path", "written": bool}."""
    import json
    pro = os.path.splitext(str(board_path))[0] + ".kicad_pro"
    if os.path.exists(pro) and not overwrite:
        return {"path": pro, "written": False}
    body = {"board": {"design_settings": {"rules": {
                "min_copper_edge_clearance": rules["min_copper_edge_clearance_mm"]}}},
            "meta": {"filename": os.path.basename(pro), "version": 1}}
    with open(pro, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(body, indent=2) + "\n")
    return {"path": pro, "written": True}


def _kicad_zone_boundary(segments) -> str:
    """KiCad zone pts: circular arcs and the straight edges between successive items."""
    items = []
    for i, (kind, *points) in enumerate(segments):
        if kind == "arc":
            fields = ("start", "mid", "end")
            coordinates = " ".join("(%s %.6f %.6f)" % (field, x, -y)
                                   for field, (x, y) in zip(fields, points))
            items.append("(arc %s)" % coordinates)
        elif segments[i - 1][0] == "line":
            # An arc already carries its two endpoints. Only a corner between
            # two straight edges needs an explicit vertex in a closed chain.
            x, y = points[0]
            items.append("(xy %.6f %.6f)" % (x, -y))
    return " ".join(items)


def _kicad_pin_marks(d, sites, g, surface_polygons, *, refine=False):
    """Place both faces' marks in board XY. Each mark stays nearest its own pin.

    Reserve the entire glyph bounding circle (including stroke), the physical
    ink radius of each dot and the full land of each plated hole. Coordinates
    returned here are shared front/back; the KiCad writer mirrors back text.
    """
    from matplotlib.path import Path as MplPath

    # Allow 1 µm for coordinate rounding on top of 0.20 mm clear ink.
    clearance, dot_radius = 0.201, 0.35
    anchors, lands = [], []
    for site in sites:
        angle = np.radians(site.angle_deg)
        center = via_ring_r(d) * np.array([np.cos(angle), np.sin(angle)])
        lands.extend((x, y, r + 0.175) for x, y, r in _site_barrels(d, site.angle_deg))
        anchors.append(center)
    anchors = np.asarray(anchors)
    # Keep the bounding disk of each mark clear of every visible foil edge.
    # A screened mark may sit on uniform solder mask if bare board is too
    # crowded. Checked distances are to the contours on both outside layers.
    paths = [MplPath(np.vstack((xy, xy[0])), closed=True) for xy in surface_polygons]

    # A coordinate grid local to the pin keeps the label physically associated
    # with its hole even on sparse boards and when chirality changes.
    count = 64 if refine else 32
    angles = np.arange(count) * (2 * np.pi / count)
    rays = np.column_stack((np.cos(angles), np.sin(angles)))
    near_pin = np.arange(0.55, 7.6, 0.15) if refine else np.arange(0.55, 4.8, 0.25)
    near_land_edge = d.r_cap + np.arange(-0.5, 3.6, 0.25)
    radii = np.unique(np.r_[near_pin, near_land_edge[near_land_edge > 0.5]])
    offsets = (radii[:, None, None] * rays[None, :, :]).reshape(-1, 2)
    candidates = []
    for i, center in enumerate(anchors):
        points = center + offsets
        distance = np.hypot(*offsets.T)
        available = np.minimum(g["half"] - np.max(np.abs(points), axis=1),
                               np.hypot(*points.T) - g["hole_r"])
        slot_distance, _ = _point_slot_distance(g, points)
        available = np.minimum(available, -slot_distance)
        for x, y, radius in lands:
            available = np.minimum(available, np.hypot(points[:, 0]-x, points[:, 1]-y) - radius)
        own = np.ones(len(points), dtype=bool)
        for j, other in enumerate(anchors):
            if i != j:
                own &= distance + 0.05 < np.linalg.norm(points-other, axis=1)
        radial_gain = np.hypot(*points.T) - np.hypot(*center)
        base_cost = distance + 0.28 * (distance - radial_gain)

        # Shared minimum distances serve both the numeral and its optional dot.
        usable = own & (available >= dot_radius + clearance)
        points, available, base_cost = points[usable], available[usable], base_cost[usable]
        edge_gap = np.full(len(points), np.inf)
        on_copper = np.zeros(len(points), dtype=bool)
        for xy, path in zip(surface_polygons, paths):
            if not len(points):
                break
            on_copper |= path.contains_points(points)
            edge_gap = np.minimum(edge_gap, _distances_to_polygon(points, xy))

        def feasible(radius):
            # 0.05 mm includes the contour tessellation and KiCad fill rounding.
            valid = (available >= radius + clearance) & (edge_gap >= radius + 0.05)
            return points[valid], base_cost[valid] + 20.0 * on_copper[valid]

        # Native 0.8 mm KiCad digits have 0.381 mm advance per half glyph
        # and 0.679 mm half height including stroke. Round both outwards.
        text_radius = np.hypot(0.40*len(str(i+1)) + 0.115, 0.70)
        if refine:
            # Physical strokes of the default 0.8 mm KiCad digits, including
            # their 0.12 mm pen and 0.015 mm rounding allowance.
            text_radius = np.hypot(0.345 + 0.382*(len(str(i+1))-1), 0.550)
        text_xy, text_cost = feasible(text_radius)
        dot_xy, dot_cost = feasible(dot_radius) if sites[i].kind == "in" else (None, None)
        candidates.append((i, text_radius, text_xy, text_cost, dot_xy, dot_cost))

    def away_from_marks(points, radius, occupied):
        keep = np.ones(len(points), dtype=bool)
        for at, size in occupied:
            keep &= np.linalg.norm(points-at, axis=1) >= radius + size + clearance
        return keep

    # Place the more constrained marks first. Try the reverse order as well
    # before rejecting a very dense custom board.
    order = sorted(candidates, key=lambda c: (len(c[2]) / (2 if c[4] is not None else 1), c[0]))
    sequences = (order, order[::-1])
    if refine:
        sequences += (candidates, candidates[::-1],
                      sorted(candidates, key=lambda c: (c[4] is None, len(c[2]))),
                      sorted(candidates, key=lambda c: (c[4] is not None, len(c[2]))))
    for sequence in sequences:
        occupied, marks = [], {}
        for i, rt, texts, tcost, dots, dcost in sequence:
            valid = away_from_marks(texts, rt, occupied)
            # A reader must associate each polarity dot with its own numeral
            # even where two terminal clusters sit very close together.
            for old_text, old_dot in marks.values():
                if old_dot is not None:
                    valid &= np.linalg.norm(texts-old_dot, axis=1) >= np.linalg.norm(old_text-old_dot) + 0.10
            tx, tc = texts[valid], tcost[valid]
            if not len(tx):
                break
            dot = None
            if dots is None:
                text = tx[np.argmin(tc)]
            else:
                valid = away_from_marks(dots, dot_radius, occupied)
                dx, dc = dots[valid], dcost[valid]
                if not len(dx):
                    break
                # Score in blocks to keep the finer search bounded in memory.
                nearest_label = np.full(len(dx), np.inf)
                for old_text, _ in marks.values():
                    nearest_label = np.minimum(nearest_label, np.linalg.norm(dx-old_text, axis=1))
                best_cost = np.inf
                for start in range(0, len(tx), 128):
                    block = tx[start:start+128]
                    sep = np.hypot(block[:, None, 0]-dx[:, 0], block[:, None, 1]-dx[:, 1])
                    gap = sep - rt - dot_radius
                    grouped = (gap >= clearance) & (gap <= 1.0) & (sep + 0.10 <= nearest_label)
                    pair = np.where(grouped, tc[start:start+128, None] + dc + gap, np.inf)
                    row, col = np.unravel_index(np.argmin(pair), pair.shape)
                    if pair[row, col] < best_cost:
                        best_cost = pair[row, col]
                        text, dot = block[row], dx[col]
                if dot is None:
                    break
                occupied.append((dot, dot_radius))
            occupied.append((text, rt))
            marks[i+1] = (text, dot)
        if len(marks) == len(sites):
            return marks
    if not refine:
        return _kicad_pin_marks(d, sites, g, surface_polygons, refine=True)
    raise ValueError("KiCad silkscreen: pin numbers and polarity dots need more room. "
                     "Increase the PCB margin or the spacing between winding terminals.")


def export_kicad(path: str, d: Derived, plan: WindingPlan, stack: Stackup,
                 pcb_margin: float = 1.5, decimate: int = 2,
                 test_points: bool = False, project_rules: bool = True, *,
                 expose_winding_terminals: bool = False) -> str:
    """Write a KiCad board file (.kicad_pcb, v8 format - KiCad 9 opens
    and migrates it on save).

    v7.10.1, project_rules=True: a project file of the same name is
    written beside the board when none is there, holding the copper-to-edge
    clearance of this artwork (kicad_design_rules()), and the same value
    stands in the title block. Under KiCad's default of 0.5 mm a zone
    refill takes copper off every winding.

    - Each copper layer's turn is a net-tied filled zone. Its editable
      boundary preserves the circular arcs and straight tangents. The
      cached fill samples the same boundary to at most 0.001 mm chord
      deviation. KiCad applies its own tolerances on subsequent fills.
    - Each winding terminal is a numbered pin. All holes in its original
      cluster share that pin. expose_winding_terminals=True adds front and
      back solder-mask openings at each IN/OUT land. Intermediate turn-link
      vias stay tented. The retired test_points mode must be False.
    - Edge.Cuts: board square, centre hole, and both leg slots
      (internal closed contours = cutouts).
    - Physical stackup table carries the copper / dielectric build.
    - KiCad requires an even copper count. An 11-layer stack declares
      12 (L1 -> F.Cu, L2..L10 -> In1..In9.Cu, L11 -> B.Cu).
      In10.Cu is a placeholder and must be omitted from physical plots.
    - KiCad's Y axis points DOWN: all Y coordinates are negated.
    """
    validate_export_names(plan)
    import uuid as _uuid

    def _uid(key):
        # hashlib, not hash(): process-salt-free -> exports reproduce
        # byte-identically across sessions
        import hashlib as _hl
        h = int(_hl.md5(repr(("pmk",) + tuple(key)).encode()).hexdigest(),
                16)
        return str(_uuid.UUID(int=h % (1 << 122) | (4 << 76), version=4))

    placements, vias, meta = assemble_stack3d(d, plan, stack)
    g = pcb_geometry(d, meta, pcb_margin)
    outline = _export_outline(d, decimate, max_sagitta_mm=0.001)
    nl = len(stack.layer_windings)
    names = ["F.Cu"] + ["In%d.Cu" % i for i in range(1, nl - 1)] + ["B.Cu"]
    if nl > 32:
        raise ValueError("KiCad v8 format supports at most 32 copper layers")
    n_cu_decl = nl + 1 if nl % 2 else nl        # even count declared
    net_no = {w.name: i + 1 for i, w in enumerate(plan.windings)}
    zthick = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0

    surface_polygons = []

    L = []
    a = L.append
    a('(kicad_pcb (version 20231014) (generator "pcbnew") '
      '(generator_version "8.0")')
    a('  (general (thickness %.6f) (legacy_teardrops no))'
      % stack_height_mm(nl, stack.cu_weight, stack.dielectric_mm))
    a('  (paper "A4")')
    a('  (title_block (comment 1 "planar_magnetics_toolkit v%s - '
      'winding sense (chirality): %s")' % (__version__, meta["chirality"]))
    if kicad_stack_note(nl):
        a('    (comment 2 "%s")' % kicad_stack_note(nl))
    # v7.10.1: the rule a zone refill needs, carried in the board file as well
    rules = kicad_design_rules(d, plan, stack, pcb_margin, test_points)
    a('    (comment 4 "Before a zone refill: Board Setup, Constraints, copper to edge '
      'clearance %.3f mm (as drawn %.3f mm, %s).")'
      % (rules["min_copper_edge_clearance_mm"], rules["as_drawn_mm"], rules["at"]))
    a('  )')
    a('  (layers')
    a('    (0 "F.Cu" signal)')
    for i in range(1, n_cu_decl - 1):
        a('    (%d "In%d.Cu" signal)' % (i, i))
    a('    (31 "B.Cu" signal)')
    a('    (44 "Edge.Cuts" user)')
    a('    (38 "B.Mask" user)')
    a('    (39 "F.Mask" user)')
    a('    (36 "B.SilkS" user "B.Silkscreen")')
    a('    (37 "F.SilkS" user "F.Silkscreen")')
    a('  )')
    a('  (setup')
    a('    (stackup')
    for i in range(nl):
        a('      (layer "%s" (type "copper") (thickness %.6f))'
          % (names[i], zthick))
        if i < nl - 1:
            a('      (layer "dielectric %d" (type "core") '
              '(thickness %.6f) (material "%s") (epsilon_r %.3f) '
              '(loss_tangent %.4f))'
              % (i + 1, stack.dielectric_mm, stack.diel_name or "dielectric",
                 stack.er, stack.tan_d))
    a('    )')
    a('    (pad_to_mask_clearance 0)')
    a('  )')
    a('  (net 0 "")')
    for w in plan.windings:
        a('  (net %d "%s")' % (net_no[w.name], w.name))
    # The editable boundary, cached fill and legend follow the same winding geometry.
    for pl in sorted(placements, key=lambda q: q.layer):
        xy = _rot2d(outline, pl.rot_deg)
        if pl.layer in (0, nl-1):
            surface_polygons.append(xy)
        lay = names[pl.layer]
        boundary = _kicad_zone_boundary(winding_segments(d, pl.rot_deg))
        pts = " ".join("(xy %.6f %.6f)" % (x, -y) for x, y in xy)
        a('  (zone (net %d) (net_name "%s") (layer "%s") (uuid "%s")'
          % (net_no[pl.winding], pl.winding, lay,
             _uid(("zone", pl.layer))))
        a('    (hatch edge 0.508)')
        # solid connection: no thermal crumbs at the 18 um crescent
        a('    (connect_pads yes (clearance 0.2))')
        a('    (min_thickness 0.1) (filled_areas_thickness no)')
        a('    (fill yes (thermal_gap 0.5) (thermal_bridge_width 0.5))')
        a('    (polygon (pts %s))' % boundary)
        a('    (filled_polygon (layer "%s") (pts %s))' % (lay, pts))
        a('  )')
    if d.via_drill_mm is None:
        raise ValueError("Enter a physical via drill diameter for PCB artwork. The solid-column model has no drill size.")
    via_sz = d.via_drill_mm + 0.35
    drill = d.via_drill_mm - 2 * d.via_plating_um / 1000.0
    terminal_layers = '"*.Cu" "*.Mask"' if expose_winding_terminals else '"*.Cu"'
    terminal_pads = []
    for i, v in enumerate(vias):
        for j, (x, y, _) in enumerate(_site_barrels(d, v.angle_deg)):
            if v.kind != "link":
                # A terminal is a pin, even when several barrels share its land.
                # Use the existing silk site number for every hole in that pin.
                terminal_pads.append(
                    '    (pad "%d" thru_hole circle (at %.6f %.6f) (size %.3f %.3f) '
                    '(drill %.3f) (layers %s) (net %d "%s") (pinfunction "%s_%s") '
                    '(uuid "%s"))'
                    % (i + 1, x, -y, via_sz, via_sz, drill, terminal_layers, net_no[v.winding],
                       v.winding, v.winding, v.kind.upper(), _uid(("terminal_pad", i, j))))
            else:
                a('  (via (at %.6f %.6f) (size %.3f) (drill %.3f) '
                  '(layers "F.Cu" "B.Cu") (net %d) (uuid "%s"))'
                  % (x, -y, via_sz, drill, net_no[v.winding], _uid(("via", i, j))))
    if terminal_pads:
        a('  (footprint "PM_WindingTerminals" (layer "F.Cu") (at 0 0) (uuid "%s")'
          % _uid(("terminals",)))
        a('    (attr through_hole board_only exclude_from_bom exclude_from_pos_files)')
        a('    (property "Reference" "W1" (at 0 0) (layer "F.SilkS") (hide yes) '
          '(uuid "%s") (effects (font (size 0.8 0.8) (thickness 0.12))))'
          % _uid(("terminal_ref",)))
        L.extend(terminal_pads)
        a('  )')
    # Physical pin identities stay the same from either face. The back
    # lettering reads normally when the manufactured board is turned over.
    marks = _kicad_pin_marks(d, vias, g, surface_polygons)
    for pin in sorted(marks):
        (x, y), dot = marks[pin]
        for face in ("F", "B"):
            justify = " (justify mirror)" if face == "B" else ""
            a('  (gr_text "%d" (at %.4f %.4f) (layer "%s.SilkS") (uuid "%s")'
              % (pin, x, -y, face, _uid(("pintxt", pin, face))))
            a('    (effects (font (size 0.8 0.8) (thickness 0.12))%s))' % justify)
            if dot is not None:
                dx, dy = dot
                a('  (gr_circle (center %.4f %.4f) (end %.4f %.4f) '
                  '(stroke (width 0.35) (type solid)) (fill solid) '
                  '(layer "%s.SilkS") (uuid "%s"))'
                  % (dx, -dy, dx + 0.175, -dy, face, _uid(("dot", pin, face))))
    # board edge: square + centre hole + two leg slots (cutouts)
    h = g["half"]
    sq = [(-h, -h), (h, -h), (h, h), (-h, h)]
    pts = " ".join("(xy %.6f %.6f)" % (x, -y) for x, y in sq)
    a('  (gr_poly (pts %s) (stroke (width 0.1) (type solid)) '
      '(fill none) (layer "Edge.Cuts") (uuid "%s"))'
      % (pts, _uid(("edge",))))
    a('  (gr_circle (center 0 0) (end %.6f 0) (stroke (width 0.1) '
      '(type solid)) (fill none) (layer "Edge.Cuts") (uuid "%s"))'
      % (g["hole_r"], _uid(("hole",))))
    for side in (+1, -1):
        for index, (kind, *points) in enumerate(_slot_segments(g, side)):
            fields = ("start", "mid", "end") if kind == "arc" else ("start", "end")
            coordinates = " ".join("(%s %.9f %.9f)" % (field, x, -y)
                                   for field, (x, y) in zip(fields, points))
            a('  (gr_%s %s (stroke (width 0.1) (type solid)) '
              '(layer "Edge.Cuts") (uuid "%s"))'
              % (kind, coordinates, _uid(("slot", side, index))))
    a(')')
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    if project_rules:
        write_kicad_project(path, rules)
    return path


def _maxwell_shape_writers(w, temp_C=None):
    def attrs(name, color, material, solve_inside):
        if material == "copper" and temp_C is not None:
            material = "PM_COPPER"
        return ('["NAME:Attributes", "Name:=", "%s", "Flags:=", "", '
                '"Color:=", "%s", "Transparency:=", 0, '
                '"PartCoordinateSystem:=", "Global", "UDMId:=", "", '
                '"MaterialValue:=", "\\"%s\\"", "SurfaceMaterialValue:=", '
                '"\\"\\"", "SolveInside:=", %s, "ShellElement:=", False, '
                '"ShellElementThickness:=", "0mm", "IsMaterialEditable:=", '
                'True, "UseMaterialAppearance:=", False, "IsLightweight:=", '
                'False]' % (name, color, material, solve_inside))

    def swept_profile(name, profile, z0, height, color, material):
        # Adjacent segments share a point index. An arc adds its through
        # point and endpoint; the last endpoint closes the covered sheet.
        points = [profile[0][1]]
        segments = []
        for kind, _start, *rest in profile:
            segment = ["NAME:PLSegment", "SegmentType:=", "Arc" if kind == "arc" else "Line",
                       "StartIndex:=", len(points) - 1, "NoOfPoints:=", len(rest) + 1]
            if kind == "arc":
                segment += ["NoOfSegments:=", "0"]  # native continuous arc
            segments.append(segment)
            points.extend(rest)
        params = [
            "NAME:PolylineParameters", "IsPolylineCovered:=", True, "IsPolylineClosed:=", True,
            ["NAME:PolylinePoints"] + [
                ["NAME:PLPoint", "X:=", "%.9fmm" % x, "Y:=", "%.9fmm" % y, "Z:=", "%.6fmm" % z0]
                for x, y in points],
            ["NAME:PolylineSegments"] + segments,
            ["NAME:PolylineXSection", "XSectionType:=", "None", "XSectionOrient:=", "Auto",
             "XSectionWidth:=", "0mm", "XSectionTopWidth:=", "0mm", "XSectionHeight:=", "0mm",
             "XSectionNumSegments:=", "0", "XSectionBendType:=", "Corner"],
        ]
        w("oEditor.CreatePolyline(%r," % params)
        w("    %s)" % attrs(name, color, material, "True"))
        w('oEditor.SweepAlongVector(["NAME:Selections", "Selections:=", "%s", '
          '"NewPartsModelFlag:=", "Model"],' % name)
        w('    ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", '
          '"DraftType:=", "Round", "CheckFaceFaceIntersection:=", False, '
          '"SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm", '
          '"SweepVectorZ:=", "%.6fmm"])' % height)

    return attrs, swept_profile


def _write_maxwell_core(w, attrs, swept_profile, core, gap_mm, t_adh_um, z_top,
                        pcb_bottom_clearance_mm, ferr_mat):
    # ---- core assembly around the PCB ----
    # v6.8: assembly-aware (E+E twins or E+I half-plus-plate) and
    # bondline-aware; v6.9: ER half on the BOTTOM and I plate on TOP,
    # and selectable PCB placement in the window. The adhesive t_adh
    # separates the pieces at the ONE joint plane: the upper piece is
    # shifted +t_adh, so the legs gap is exactly t_adh and, with the
    # pole tip(s) recessed for the ground gap, the center separation is
    # g + t_adh - matching assembly_A_L_nH(). The bondline volume is
    # left as vacuum (adhesive er is irrelevant to the magnetostatic
    # solve). ALL core geometry uses NOMINAL dims; MMC exists only in
    # the fit/budget checks.
    wh = core.window_h_nom
    pth = core.plate_nom
    t_adh = t_adh_um * 1e-3                        # mm
    ei = core.wound_halves == 1                    # E+I assembly
    ca, cb = core.a_nom, core.bd_nom
    win_nom = core.window_total_nom
    w("")
    if gap_mm < 0 or gap_mm >= win_nom:
        raise ValueError(
            "center-post gap must satisfy 0 <= gap < %.3f mm (assembly "
            "window height); got %.3f" % (win_nom, gap_mm))
    # PCB placement: z_wf = window floor. None -> centered (legacy).
    if pcb_bottom_clearance_mm is None:
        c_bot = (win_nom - z_top) / 2.0
        place = "centered in the window"
    else:
        c_bot = pcb_bottom_clearance_mm
        place = "%.3f mm above the window floor" % c_bot
    if c_bot < 0 or z_top + c_bot > win_nom:
        raise ValueError(
            "PCB does not fit: stack %.3f + bottom clearance %.3f "
            "exceeds the %.3f mm nominal window" % (z_top, c_bot,
                                                    win_nom))
    z_wf = -c_bot                                  # window floor z
    w("# Core assembly: %s, NOMINAL dims, ferrite."
      % ("ER half below + I plate on top" if ei else "dual ER halves"))
    # v7.6: outer legs and plates follow the datasheet outline (window arc,
    # leg-tip flats at half the leg opening, corner radii) instead of a box
    # with the window cylinder subtracted.
    leg_frame = core_leg_frame(core, mmc=False)
    leg_shape = _slot_shape(leg_frame)
    w("# Outer legs: %s; corner radii %.2f / %.2f mm (outside / leg tip)."
      % ("leg-tip flats %.3f mm apart" % core.c_nom
         if leg_shape["kind"] == "flat" else "window arc to the leg edge",
         leg_shape["ro"], leg_shape["rt"]))

    def plate(name, z0, height):
        hx, hy = ca / 2, cb / 2
        r = min(core.r_outer, hx, hy)
        if r <= 0:
            w('oEditor.CreateBox(["NAME:BoxParameters", "XPosition:=", '
              '"%.6fmm", "YPosition:=", "%.6fmm", "ZPosition:=", "%.6fmm", '
              '"XSize:=", "%.6fmm", "YSize:=", "%.6fmm", "ZSize:=", "%.6fmm"],'
              % (-hx, -hy, z0, ca, cb, height))
            w("    %s)" % attrs(name, "(110 110 125)", ferr_mat, "True"))
            return
        k = r * (1 - np.sqrt(0.5))                 # arc mid-point inset
        profile = []
        corners = ((hx, hy), (-hx, hy), (-hx, -hy), (hx, -hy))
        for i, (cx, cy) in enumerate(corners):
            sx, sy = np.sign(cx), np.sign(cy)
            px, py = corners[i - 1]
            vertical = i % 2 == 0                   # side arriving at this corner
            if vertical:
                start, end = (cx, py - np.sign(py) * r), (cx, cy - sy * r)
                arc_end = (cx - sx * r, cy)
            else:
                start, end = (px - np.sign(px) * r, cy), (cx - sx * r, cy)
                arc_end = (cx, cy - sy * r)
            profile.append(("line", start, end))
            profile.append(("arc", end, (cx - sx * k, cy - sy * k), arc_end))
        swept_profile(name, profile, z0, height, "(110 110 125)", ferr_mat)

    if gap_mm > 0:
        w("# CENTER-POST gap %.3f mm (%s)." % (gap_mm,
          "pole tip recessed by g" if ei else
          "each pole tip recessed by g/2"))
    if t_adh > 0:
        w("# ADHESIVE BONDLINE %.1f um: upper piece shifted +t, legs"
          % t_adh_um)
        w("# gap = t, center separation = g + t (assembly_A_L_nH).")
    w("# PCB %s: clearance %.3f mm below / %.3f mm above the copper"
      % (place, c_bot, win_nom - z_top - c_bot))
    w("# stack (budget requires >= cu2core_z at MMC window).")
    if ei:
        iph = core.plate_h_nom if core.plate_h_nom else pth
        # I PLATE ON TOP: bottom face t_adh above the ER leg tops
        plate("CORE_TOP", z_wf + wh + t_adh, iph)
        halves = [("BOT", z_wf)]
    else:
        halves = [("BOT", z_wf), ("TOP", z_wf + wh + t_adh)]
    w("# Leftover window space stays empty (vacuum).")
    g_half = gap_mm if ei else gap_mm / 2.0        # recess PER POLE TIP
    for tag, leg_z0 in halves:
        up = (tag == "TOP")
        plate_z0 = leg_z0 + wh if up else leg_z0 - pth
        plate("CORE_%s" % tag, plate_z0, pth)
        pole_z0 = leg_z0 + (g_half if up else 0.0)  # E+I: BOT pole is
        # built g shorter from below its tip via the height term next
        w('oEditor.CreateCylinder(["NAME:CylinderParameters", "XCenter:=", '
          '"0mm", "YCenter:=", "0mm", "ZCenter:=", "%.6fmm", "Radius:=", '
          '"%.6fmm", "Height:=", "%.6fmm", "WhichAxis:=", "Z", '
          '"NumSides:=", "0"],'
          % (pole_z0, core.din_nom / 2, wh - g_half))
        w("    %s)" % attrs("POLE_%s" % tag, "(110 110 125)", ferr_mat,
                            "True"))
        for stag, side in (("R", +1), ("L", -1)):
            swept_profile("LEG_%s_%s" % (tag, stag),
                          _slot_segments(leg_frame, side), leg_z0, wh, "(110 110 125)", ferr_mat)
        w('oEditor.Unite(["NAME:Selections", "Selections:=", '
          '"CORE_%s,POLE_%s,LEG_%s_R,LEG_%s_L"],' % (tag, tag, tag, tag))
        w('    ["NAME:UniteParameters", "KeepOriginals:=", False])')


def _write_maxwell_region(w):
    w('oEditor.CreateRegion(["NAME:RegionParameters", '
      '"+XPaddingType:=", "Percentage Offset", "+XPadding:=", "100", '
      '"-XPaddingType:=", "Percentage Offset", "-XPadding:=", "100", '
      '"+YPaddingType:=", "Percentage Offset", "+YPadding:=", "100", '
      '"-YPaddingType:=", "Percentage Offset", "-YPadding:=", "100", '
      '"+ZPaddingType:=", "Percentage Offset", "+ZPadding:=", "100", '
      '"-ZPaddingType:=", "Percentage Offset", "-ZPadding:=", "100"],')
    w('    ["NAME:Attributes", "Name:=", "Region", "Flags:=", '
      '"Wireframe#", "Color:=", "(255 255 255)", "Transparency:=", 1, '
      '"PartCoordinateSystem:=", "Global", "UDMId:=", "", '
      '"MaterialValue:=", "\\"vacuum\\"", "SurfaceMaterialValue:=", '
      '"\\"\\"", "SolveInside:=", True, "ShellElement:=", False, '
      '"ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, '
      '"UseMaterialAppearance:=", False, "IsLightweight:=", False])')


def export_maxwell_script(path: str, d: Derived, plan: WindingPlan,
                          stack: Stackup, pcb_margin: float = 1.5,
                          decimate: int = 4,
                          design_name: str = "planar_transformer",
                          core: CoreDims = None,
                          gap_mm: float = 0.0, mat: dict = None,
                          material_grade: str = None,
                          t_adh_um: float = 0.0,
                          pcb_bottom_clearance_mm: float = None,
                          temp_C: float = None,
                          layer_bodies: bool = False) -> str:
    """Write an Ansys Electronics Desktop (Maxwell 3D) build script.

    Run inside AEDT: Tools -> Run Script. Builds NATIVE ACIS geometry:
      - every turn as a closed, covered boundary of native arcs and lines,
        swept to true copper thickness
      - through via columns as cylinders
      - all copper of each winding united into ONE conductor object (P1, S1)
      - PCB dielectric block (external edge = pcb_margin past the vias;
        internal pole hole + leg slots from the entered PCB parameters)
      - dielectric boolean: PCB minus copper (copper kept), per request
      - the selected nominal core assembly, center-post gap and bondline;
        the PCB can be centered in the window or placed at a specified height.
    Coordinates are in mm with true z. The magnetostatic build includes
    the region, terminal sheets, excitations, inductance matrix and setup.
    Script is Python2/3 compatible for old (IronPython) and new AEDT.
    decimate is retained for callers of the sampled-outline exporter; the
    native winding contour is independent of the sampling step.

    layer_bodies=True (v7.9, used by export_q3d_script(layers_as_nets=True))
    builds the capacitance model instead: ONE conductor object PER COPPER
    LAYER, named like its turn (P1_t1_L02). Every via barrel is cut between
    the layers it joins, so each layer keeps its own length of barrel and
    no two layers touch; a terminal pin stays with the layer whose barrel
    reaches that face of the board. The core is built from a conductor
    material so that it is a body the field solver can float. The loop
    jumpers and excitations written after the geometry still name the
    windings: that block is only valid for the default build.
    """
    validate_export_names(plan)
    _check_aedt_label(design_name, "design")
    if material_grade is not None:
        _check_aedt_label(material_grade, "material")
    if core is None:
        core = CoreDims()
    if not np.isfinite([gap_mm, t_adh_um]).all() or gap_mm < 0 or t_adh_um < 0:
        raise ValueError("Gap and adhesive thickness must be finite and nonnegative")
    if pcb_bottom_clearance_mm is not None and not np.isfinite(pcb_bottom_clearance_mm):
        raise ValueError("PCB bottom clearance must be finite")
    placements, vias, meta = assemble_stack3d(d, plan, stack)
    g = pcb_geometry(d, meta, pcb_margin)
    colors = winding_colors(plan)
    _validate_outline_step(decimate)
    Rv, rc = meta["via_ring_r"], meta["via_cyl_r"]
    t_cu = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0
    n = len(stack.layer_windings)   # v7.1.2: UTILIZED layers incl. blanks
    pitch = meta["layer_pitch"]
    z_top = (n - 1) * pitch + t_cu           # board thickness

    def rgb(name):
        hx = colors[name].lstrip("#")
        return "(%d %d %d)" % tuple(int(hx[i:i + 2], 16) for i in (0, 2, 4))

    L = []
    w = L.append
    w("# -*- coding: utf-8 -*-")
    w("# " + "=" * 76)
    w("# Ansys Maxwell 3D build script - generated by planar_magnetics_toolkit")
    w("# toolkit v%s - winding sense (chirality): %s"
      % (__version__, meta["chirality"]))
    w("# Run inside AEDT: Tools -> Run Script. Units: mm.")
    w("# " + "=" * 76)
    w("import ScriptEnv")
    w('ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")')
    w("oDesktop.RestoreWindow()")
    w("oProject = oDesktop.NewProject()")
    w('oProject.InsertDesign("Maxwell 3D", "%s", "Magnetostatic", "")'
      % design_name)
    w('oDesign = oProject.SetActiveDesign("%s")' % design_name)
    w('oEditor = oDesign.SetActiveEditor("3D Modeler")')
    w('oEditor.SetModelUnits(["NAME:Units Parameter", "Units:=", "mm", '
      '"Rescale:=", False])')
    if mat is not None:
        ferr_mat = "FERRITE_%s" % (material_grade or "GRADE").replace(
            " ", "_")
        cond = (1.0 / mat["rho_ohm_m"]) if mat.get("rho_ohm_m") else \
            (mat.get("bulk_conductivity_S_m") or 0.0)
        chain = mat.get("A_L_model") == "mu_i_chain"
        mu_fea = mat["mu_i"] if chain else mat["mu_e"]
        if chain:
            w("# Custom linear ferrite: mu_r = mu_i (%d). v6.8: the"
              % mu_fea)
            w("# mating interface is PHYSICAL in this geometry (bondline")
            w("# t_adh separates the pieces), so the material must NOT")
            w("# also encode it - mu_i here + t_adh in geometry replaces")
            w("# the old mu_e-with-perfect-mating convention. At t_adh=0")
            w("# the solved L_m is the perfect-mating value, ABOVE the")
            w("# catalog A_L - expected, not an error.")
        else:
            w("# Custom linear ferrite: mu_r = mu_e (%d) so the solved "
              "L-matrix" % mu_fea)
            w("# is directly comparable to the A_L-anchored analytic numbers")
            w("# (mu_e, not mu_i: the modeled halves mate perfectly, and mu_e")
            w("# already encodes the real mating-surface gap).")
        w("# Conductivity: %s"
          % ("1/rho from the material spec" if cond else
             "set it from the material spec (matters for C-with-core)"))
        dens = mat.get("density_kg_m3")
        # saturation flux density: prefer the hotter (100 C) value as
        # the conservative limit, fall back to 25 C. Emitted as a
        # material attribute for reference / nonlinear setups; the
        # linear magnetostatic and eddy solves here use permeability,
        # but carrying it keeps the material self-describing.
        Bsat_mT = (mat.get("B_mT_100C") or mat.get("B_mT_25C"))
        w("# Material properties emitted: permeability, conductivity,")
        w("# mass density%s%s. (Linear mu solve; saturation is carried"
          % (", saturation B" if Bsat_mT else "",
             "" if dens else " [density MISSING from JSON]"))
        w("# as an attribute, not enforced - use a BH curve for a")
        w("# nonlinear run.)")
        w("oDefinitionManager = oProject.GetDefinitionManager()")
        props = ['"permittivity:=", "1"',
                 '"permeability:=", "%d"' % mu_fea,
                 '"conductivity:=", "%.6g"' % cond]
        if dens:
            props.append('"mass_density:=", "%g"' % dens)
        if Bsat_mT:
            props.append('"saturation_mag:=", "%gTesla"'
                         % (Bsat_mT / 1000.0))
        w('oDefinitionManager.AddMaterial(["NAME:%s", '
          '"CoordinateSystemType:=", "Cartesian", "BulkOrSurfaceType:=", 1,'
          % ferr_mat)
        w('    ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]],')
        w('    ' + ', '.join(props) + '])')
    else:
        ferr_mat = "ferrite"
    pcb_mat = "PCB_DIEL_" + re.sub(r"[^A-Za-z0-9]+", "_",
                                   stack.diel_name).strip("_").upper()
    w("# PCB dielectric from the selected stack material: %s"
      % stack.diel_name)
    w("oDefinitionManager = oProject.GetDefinitionManager()")
    w('oDefinitionManager.AddMaterial(["NAME:%s", '
      '"CoordinateSystemType:=", "Cartesian", "BulkOrSurfaceType:=", 1,'
      % pcb_mat)
    w('    ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]],')
    w('    "permittivity:=", "%g", "dielectric_loss_tangent:=", "%g"])'
      % (stack.er, stack.tan_d))
    w("")

    if temp_C is not None:
        if not np.isfinite(temp_C) or not -75 <= temp_C <= 250:
            raise ValueError("Copper temperature must be between −75 and 250 °C")
        sigma_cu = 1000.0 / _rho_cu(temp_C)  # ohm·mm to S/m
        w("# Copper at %.3f C; conductivity %.9g S/m." % (temp_C, sigma_cu))
        w('oDefinitionManager.AddMaterial(["NAME:PM_COPPER", '
          '"CoordinateSystemType:=", "Cartesian", "BulkOrSurfaceType:=", 1, '
          '["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]], '
          '"conductivity:=", "%.9g", "permeability:=", "1"])' % sigma_cu)

    if layer_bodies:
        w("# Capacitance model: the ferrite is built as a conductor so that it is")
        w("# a body of one potential, free to float. Its conductivity has no")
        w("# other role in a capacitance solve.")
        w('oDefinitionManager.AddMaterial(["NAME:PM_CORE_CONDUCTOR", '
          '"CoordinateSystemType:=", "Cartesian", "BulkOrSurfaceType:=", 1, '
          '["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]], '
          '"conductivity:=", "1e+06", "permeability:=", "1"])')
        ferr_mat = "PM_CORE_CONDUCTOR"

    attrs, swept_profile = _maxwell_shape_writers(w, temp_C)

    winding_parts = {wd.name: [] for wd in plan.windings}
    layer_parts = {}                      # layer_bodies: turn object -> its parts

    for pl in sorted(placements, key=lambda q: q.layer):
        name = layer_net_name(pl)
        winding_parts[pl.winding].append(name)
        layer_parts[name] = [name]
        swept_profile(name, winding_segments(d, pl.rot_deg), pl.z_mm, t_cu,
                      rgb(pl.winding), "copper")
        w("")

    if d.via_drill_mm is not None:
        w("# REAL PLATED VIAS (v6): per site, %d barrel(s) of %.2f mm"
          % (d.vias_per_site, d.via_drill_mm))
        w("# drill with %.0f um wall (tube = outer minus bore), spaced"
          % d.via_plating_um)
        w("# %.2f mm along the ring tangent. Wall << skin depth at any"
          % (d.via_drill_mm + 0.5))
        w("# frequency of interest, so the whole barrel conducts.")
    bore_tools = {wd.name: [] for wd in plan.windings}
    layer_bores = {name: [] for name in layer_parts}     # layer_bodies only
    pin_owner = {}                                        # (winding, kind) -> (top, bottom) body
    if layer_bodies:
        w("# ONE CONDUCTOR PER LAYER: every barrel is cut between the layers it")
        w("# joins (a gap of one dielectric thickness, centred between the facing")
        w("# copper faces), so each layer keeps its own length of barrel.")

        def barrel(name, x, y, radius, z0, height, material):
            w('oEditor.CreateCylinder(["NAME:CylinderParameters", '
              '"XCenter:=", "%.6fmm", "YCenter:=", "%.6fmm", '
              '"ZCenter:=", "%.6fmm", "Radius:=", "%.6fmm", "Height:=", '
              '"%.6fmm", "WhichAxis:=", "Z", "NumSides:=", "0"],'
              % (x, y, z0, radius, height))
            w("    %s)" % attrs(name, rgb(v.winding), material,
                                "True" if material == "copper" else "False"))

        for i, (v, spans) in enumerate(zip(vias, via_barrel_spans(
                placements, vias, plan, stack))):
            cx = Rv * np.cos(np.radians(v.angle_deg))
            cy = Rv * np.sin(np.radians(v.angle_deg))
            owners = [layer_net_name(pl) for pl, _, _ in spans]
            if v.kind in ("in", "out"):
                pin_owner[(v.winding, v.kind)] = (owners[0], owners[-1])
            th = np.radians(v.angle_deg)
            tx, ty = -np.sin(th), np.cos(th)
            rx, ry = np.cos(th), np.sin(th)
            drilled = d.via_drill_mm is not None
            r_o = d.via_drill_mm / 2.0 if drilled else rc
            for j, (ot, orr) in enumerate(via_cluster_offsets(d)):
                bx = cx + ot * tx + orr * rx
                by = cy + ot * ty + orr * ry
                stem = "VIA_%s_%d_%d" % (v.winding, i, j)
                for owner, (pl, z_lo, z_hi) in zip(owners, spans):
                    name = "%s_L%02d" % (stem, pl.layer + 1)
                    layer_parts[owner].append(name)
                    barrel(name, bx, by, r_o, z_lo, z_hi - z_lo, "copper")
                if drilled:
                    barrel(stem + "_H", bx, by, r_o - d.via_plating_um / 1000.0,
                           0.0, z_top, "vacuum")
                    bore_tools[v.winding].append(stem + "_H")
                    for owner in owners:
                        layer_bores[owner].append(stem + "_H")
    else:
        for i, v in enumerate(vias):
            cx = Rv * np.cos(np.radians(v.angle_deg))
            cy = Rv * np.sin(np.radians(v.angle_deg))
            if d.via_drill_mm is None:
                name = "VIA_%s_%d" % (v.winding, i)
                winding_parts[v.winding].append(name)
                w('oEditor.CreateCylinder(["NAME:CylinderParameters", '
                  '"XCenter:=", "%.6fmm", "YCenter:=", "%.6fmm", '
                  '"ZCenter:=", "0mm", "Radius:=", "%.6fmm", "Height:=", '
                  '"%.6fmm", "WhichAxis:=", "Z", "NumSides:=", "0"],'
                  % (cx, cy, rc, z_top))
                w("    %s)" % attrs(name, rgb(v.winding), "copper", "True"))
                continue
            th = np.radians(v.angle_deg)
            tx, ty = -np.sin(th), np.cos(th)
            rx, ry = np.cos(th), np.sin(th)
            r_o = d.via_drill_mm / 2.0
            r_i = r_o - d.via_plating_um / 1000.0
            for j, (ot, orr) in enumerate(via_cluster_offsets(d)):
                bx = cx + ot * tx + orr * rx
                by = cy + ot * ty + orr * ry
                name = "VIA_%s_%d_%d" % (v.winding, i, j)
                winding_parts[v.winding].append(name)
                w('oEditor.CreateCylinder(["NAME:CylinderParameters", '
                  '"XCenter:=", "%.6fmm", "YCenter:=", "%.6fmm", '
                  '"ZCenter:=", "0mm", "Radius:=", "%.6fmm", "Height:=", '
                  '"%.6fmm", "WhichAxis:=", "Z", "NumSides:=", "0"],'
                  % (bx, by, r_o, z_top))
                w("    %s)" % attrs(name, rgb(v.winding), "copper", "True"))
                w('oEditor.CreateCylinder(["NAME:CylinderParameters", '
                  '"XCenter:=", "%.6fmm", "YCenter:=", "%.6fmm", '
                  '"ZCenter:=", "0mm", "Radius:=", "%.6fmm", "Height:=", '
                  '"%.6fmm", "WhichAxis:=", "Z", "NumSides:=", "0"],'
                  % (bx, by, r_i, z_top))
                w("    %s)" % attrs(name + "_H", rgb(v.winding), "vacuum",
                                    "False"))
                bore_tools[v.winding].append(name + "_H")
    w("")

    if layer_bodies:
        w("# unite each layer with its own pieces of barrel: one conductor per layer")
        for name, parts in layer_parts.items():
            w('oEditor.Unite(["NAME:Selections", "Selections:=", "%s"],'
              % ",".join(parts))
            w('    ["NAME:UniteParameters", "KeepOriginals:=", False])')
            if layer_bores[name]:
                w('oEditor.Subtract(["NAME:Selections", "Blank Parts:=", "%s", '
                  '"Tool Parts:=", "%s"], ["NAME:SubtractParameters", '
                  '"KeepOriginals:=", True])' % (name, ",".join(layer_bores[name])))
    else:
        w("# unite all copper of each winding into one conductor object")
        for wd in plan.windings:
            parts = winding_parts[wd.name]
            w('oEditor.Unite(["NAME:Selections", "Selections:=", "%s"],'
              % ",".join(parts))
            w('    ["NAME:UniteParameters", "KeepOriginals:=", False])')
            w('oEditor.ChangeProperty(["NAME:AllTabs", ["NAME:Geometry3DAttributeTab",'
              ' ["NAME:PropServers", "%s"], ["NAME:ChangedProps",'
              ' ["NAME:Name", "Value:=", "%s"]]]])' % (parts[0], wd.name))
            # Drill the entire united conductor. Hollowing only the barrel
            # left discs of copper across its bore on every connected layer.
            if bore_tools[wd.name]:
                w('oEditor.Subtract(["NAME:Selections", "Blank Parts:=", "%s", '
                  '"Tool Parts:=", "%s"], ["NAME:SubtractParameters", '
                  '"KeepOriginals:=", True])' % (wd.name, ",".join(bore_tools[wd.name])))
    w("")

    h = g["half"]
    w("# PCB dielectric block with internal cutouts")
    w('oEditor.CreateBox(["NAME:BoxParameters", "XPosition:=", "%.6fmm", '
      '"YPosition:=", "%.6fmm", "ZPosition:=", "0mm", "XSize:=", "%.6fmm", '
      '"YSize:=", "%.6fmm", "ZSize:=", "%.6fmm"],'
      % (-h, -h, 2 * h, 2 * h, z_top))
    w("    %s)" % attrs("PCB", "(160 160 130)", pcb_mat, "True"))
    w('oEditor.CreateCylinder(["NAME:CylinderParameters", "XCenter:=", "0mm", '
      '"YCenter:=", "0mm", "ZCenter:=", "-1mm", "Radius:=", "%.6fmm", '
      '"Height:=", "%.6fmm", "WhichAxis:=", "Z", "NumSides:=", "0"],'
      % (g["hole_r"], z_top + 2))
    w("    %s)" % attrs("CUT_POLE", "(120 120 120)", "vacuum", "True"))
    for side, label in ((+1, "R"), (-1, "L")):
        swept_profile("CUT_SLOT_" + label, _slot_segments(g, side), -1.0, z_top + 2,
                      "(120 120 120)", "vacuum")
    w('oEditor.Subtract(["NAME:Selections", "Blank Parts:=", "PCB", '
      '"Tool Parts:=", "CUT_POLE,CUT_SLOT_R,CUT_SLOT_L"],')
    w('    ["NAME:SubtractParameters", "KeepOriginals:=", False])')
    w("")
    w("# subtract windings + vias from the dielectric (copper is kept)")
    w('oEditor.Subtract(["NAME:Selections", "Blank Parts:=", "PCB", '
      '"Tool Parts:=", "%s"],' % ",".join(
          layer_parts if layer_bodies else [wd.name for wd in plan.windings]))
    w('    ["NAME:SubtractParameters", "KeepOriginals:=", True])')
    bores = [name for group in bore_tools.values() for name in group]
    if bores:
        w('oEditor.Subtract(["NAME:Selections", "Blank Parts:=", "PCB", '
          '"Tool Parts:=", "%s"], ["NAME:SubtractParameters", '
          '"KeepOriginals:=", False])' % ",".join(bores))
    _write_maxwell_core(w, attrs, swept_profile, core, gap_mm, t_adh_um, z_top,
                        pcb_bottom_clearance_mm, ferr_mat)
    # ---- loop closure jumpers + excitations + matrix + setup ----
    # Each winding is closed with a copper jumper above the board:
    # radial stub out from each terminal via, an arc at R_j through the
    # winding axis, radial stub back. Radial stubs clear adjacent vias by
    # Rv*sin(2*theta_v) ~ 3.5 mm for every turn count; the arc midpoint is
    # ALWAYS on the winding axis, so the 1 A current excitation sheet is an
    # axis-aligned rectangle at x = 0 crossing the jumper there.
    # NOTE for comparisons: jumpers add a few nH of partial inductance to
    # the L-matrix diagonals - negligible vs the uH magnetizing terms, but
    # NOT negligible vs the ~10 nH leakage; extract leakage from k or from
    # an energy difference, not from L diagonals alone.
    from planar_magnetics_fixture import JUMPER_HEIGHT_MM, PIN_HEIGHT_MM, PIN_OVERLAP_MM
    pin_h = PIN_HEIGHT_MM
    w("# 1 mm terminal pins on both ends of each terminal via - physical")
    w("# hardware features shared by ALL exports (magnetostatic, eddy,")
    w("# Q3D; Q3D assigns Source/Sink on the TOP pin faces). For the")
    w("# Maxwell loop excitation they are dead stubs, kept for geometry")
    w("# and STEP fidelity.")
    for wd in plan.windings:
        pin_names = []
        for v in vias:
            if v.winding != wd.name or v.kind not in ("in", "out"):
                continue
            cxp = Rv * np.cos(np.radians(v.angle_deg))
            cyp = Rv * np.sin(np.radians(v.angle_deg))
            for tag, zp in (("TOP", z_top), ("BOT", -pin_h)):
                nm = "PIN_%s_%s_%s" % (wd.name, v.kind.upper(), tag)
                pin_names.append(nm)
                w('oEditor.CreateCylinder(["NAME:CylinderParameters", '
                  '"XCenter:=", "%.6fmm", "YCenter:=", "%.6fmm", '
                  '"ZCenter:=", "%.6fmm", "Radius:=", "%.6fmm", '
                  '"Height:=", "%.6fmm", "WhichAxis:=", "Z", '
                  '"NumSides:=", "0"],'
                  % (cxp, cyp, zp, meta["via_cyl_r"], pin_h))
                w("    %s)" % attrs(nm, "(200 170 0)", "copper", "True"))
        if layer_bodies:
            # each pin joins the layer whose barrel reaches that board face
            for kind in ("in", "out"):
                for tag, owner in zip(("TOP", "BOT"), pin_owner[(wd.name, kind)]):
                    w('oEditor.Unite(["NAME:Selections", "Selections:=", '
                      '"%s,PIN_%s_%s_%s"],' % (owner, wd.name, kind.upper(), tag))
                    w('    ["NAME:UniteParameters", "KeepOriginals:=", False])')
            continue
        w('oEditor.Unite(["NAME:Selections", "Selections:=", "%s,%s"],'
          % (wd.name, ",".join(pin_names)))
        w('    ["NAME:UniteParameters", "KeepOriginals:=", False])')
    w("")
    w("# === MAXWELL-EXCITATION-BEGIN ===")
    rc_v = meta["via_cyl_r"]
    # width = full pin diameter, so the strip completely covers each
    # terminal pin's top face (the old 1 mm stubs covered <50% of it and
    # left the pin's circular edge poking out - the "notch")
    w_j, h_j = 2.0 * rc_v, JUMPER_HEIGHT_MM
    # ELEVATED onto the top pins (1 mm standoff): at the old height the
    # stubs ran 20 um above the top-layer copper - a proximity pair at
    # delta/5 that multiplied the test-lead loss several-fold (measured).
    # The loop now runs winding -> via -> top pin -> jumper -> pin -> via.
    z_j = z_top + pin_h - PIN_OVERLAP_MM + h_j / 2.0   # dips 0.02 into the pin tops
    theta_v = via_pitch_deg(d)
    # Centered ON the via ring. The old design stood off radially and
    # reached in with stubs because at board level an arc at Rv would
    # have touched every intervening LINK via and shorted all the turns
    # together. Elevating onto the 1 mm pins removed that constraint:
    # the link vias stop at the board surface, so this strip clears them
    # by pin_h - 0.02 = 0.98 mm of air.
    R_j = Rv
    # v6.5 FIX: the jumper arc must be centred on the winding's OWN
    # resolved region axis. This was a hard-coded {primary: 270,
    # secondary: 90} until v6.4.1 - harmless while each role held one
    # winding, but with two secondaries BOTH arcs were built about 90
    # deg, so each spanned S1_out .. S2_in: it shorted the two outputs
    # together and closed neither loop (S1_in and S2_out were left
    # dangling). Always take the axis from assemble_stack3d.
    axis_of = meta["axes_deg"]
    for wd in plan.windings:
        ax_deg = axis_of[wd.name]
        a_in = ax_deg - wd.turns * theta_v
        a_out = ax_deg + wd.turns * theta_v
        # ONE simple planar polygon swept straight up in Z - the same
        # Parasolid pathway as every coil (a Z-sweep of a simple polygon
        # cannot self-intersect, unlike the rectangular-XSection path
        # sweep, whose corner miters fail the sweep check when arc chords
        # are shorter than the profile half-width).
        z0_j = z_j - h_j / 2.0
        R_i, R_o = R_j - w_j / 2.0, R_j + w_j / 2.0
        # extend past each terminal pin centre by the angle its radius
        # subtends, so the strip covers the end pin faces completely
        a_ext = np.degrees(np.arcsin(rc_v / Rv))
        a_in -= a_ext
        a_out += a_ext

        def _emit_poly(nm, poly):
            pp, sg = [], []
            for px, py in poly:
                pp.append('["NAME:PLPoint", "X:=", "%.6fmm", "Y:=", '
                          '"%.6fmm", "Z:=", "%.6fmm"]' % (px, py, z0_j))
            pp.append('["NAME:PLPoint", "X:=", "%.6fmm", "Y:=", '
                      '"%.6fmm", "Z:=", "%.6fmm"]'
                      % (poly[0][0], poly[0][1], z0_j))
            for i3 in range(len(poly)):
                sg.append('["NAME:PLSegment", "SegmentType:=", "Line", '
                          '"StartIndex:=", %d, "NoOfPoints:=", 2]' % i3)
            w("oEditor.CreatePolyline(")
            w('    ["NAME:PolylineParameters", "IsPolylineCovered:=", '
              'True, "IsPolylineClosed:=", True,')
            w('     ["NAME:PolylinePoints", %s],' % ", ".join(pp))
            w('     ["NAME:PolylineSegments", %s],' % ", ".join(sg))
            w('     ["NAME:PolylineXSection", "XSectionType:=", "None", '
              '"XSectionOrient:=", "Auto", "XSectionWidth:=", "0mm", '
              '"XSectionTopWidth:=", "0mm", "XSectionHeight:=", "0mm", '
              '"XSectionNumSegments:=", "0", "XSectionBendType:=", '
              '"Corner"]],')
            w("    %s)" % attrs(nm, rgb(wd.name), "copper", "True"))
            w('oEditor.SweepAlongVector(["NAME:Selections", '
              '"Selections:=", "%s", "NewPartsModelFlag:=", "Model"],'
              % nm)
            w('    ["NAME:VectorSweepParameters", "DraftAngle:=", '
              '"0deg", "DraftType:=", "Round", '
              '"CheckFaceFaceIntersection:=", False, "SweepVectorX:=", '
              '"0mm", "SweepVectorY:=", "0mm", "SweepVectorZ:=", '
              '"%.6fmm"])' % h_j)

        M = max(int((a_out - a_in) / 4.0), 8) + 1
        if M % 2 == 1:
            M += 1        # EVEN point count: no vertex at the winding
                          # axis, so flat chord faces straddle x = 0 and
                          # the excitation sheet seats on FACES, not on a
                          # knife-edge vertex line
        angs = np.linspace(a_in, a_out, M)
        strip = [(R_o * np.cos(np.radians(a)), R_o * np.sin(np.radians(a)))
                 for a in angs]
        strip += [(R_i * np.cos(np.radians(a)),
                   R_i * np.sin(np.radians(a))) for a in angs[::-1]]
        _emit_poly("JMP_%s" % wd.name, strip)
        w('oEditor.Unite(["NAME:Selections", "Selections:=", "%s,JMP_%s"],'
          % (wd.name, wd.name))
        w('    ["NAME:UniteParameters", "KeepOriginals:=", False])')
        # sheet extents: the strip walls at the arc midpoint are the
        # flat chords between the two vertices straddling it, at
        # distance R*cos(half-step) from centre.
        #
        # The rectangle is built in the YZ plane (normal +X) exactly as
        # before - correct as-is when the winding axis is +y or -y - and
        # then rotated about Z onto a non-cardinal axis. The rotation is
        # emitted ONLY when it is nonzero, so a 90/270 design produces
        # the identical script text (and the identical +X reference
        # direction) that the sign convention was validated against.
        # Rotations here are always < 90 deg, so the reference direction
        # never flips: equal-phase excitation still means ampere-turn
        # CANCELLATION.
        d_half = np.radians((a_out - a_in) / (M - 1) / 2.0)
        up = np.sin(np.radians(ax_deg)) >= 0
        sgn = 1.0 if up else -1.0
        rot_deg = ax_deg - (90.0 if up else 270.0)
        rot_deg = (rot_deg + 180.0) % 360.0 - 180.0
        y_lo = sgn * (R_j + w_j / 2.0) * np.cos(d_half)
        y_hi = sgn * (R_j - w_j / 2.0) * np.cos(d_half)
        y0, y1 = min(y_lo, y_hi), max(y_lo, y_hi)
        w('oEditor.CreateRectangle(["NAME:RectangleParameters", '
          '"IsCovered:=", True, "XStart:=", "0mm", "YStart:=", "%.6fmm", '
          '"ZStart:=", "%.6fmm", "Width:=", "%.6fmm", "Height:=", '
          '"%.6fmm", "WhichAxis:=", "X"],'
          % (y0, z_j - h_j / 2.0, y1 - y0, h_j))
        w("    %s)" % attrs("ISECT_%s" % wd.name, "(255 255 0)", "vacuum",
                            "True"))
        if abs(rot_deg) > 1e-9:
            w("# swing the terminal sheet onto %s\'s region axis "
              "(%.3f deg)" % (wd.name, ax_deg))
            w('oEditor.Rotate(["NAME:Selections", "Selections:=", '
              '"ISECT_%s", "NewPartsModelFlag:=", "Model"],' % wd.name)
            w('    ["NAME:RotateParameters", "RotateAxis:=", "Z", '
              '"RotateAngle:=", "%.6fdeg"])' % rot_deg)
    w("")
    w("# re-carve the PCB (defensive: the elevated jumper clears the")
    w("# board entirely, but any copper/dielectric overlap would break")
    w("# conduction-path detection) - subtract the")
    w("# finished windings from the PCB once more so validation sees no")
    w("# intersecting parts (intersections also break conduction-path")
    w("# detection, which is what made the excitations report 'not on")
    w("# any conduction path')")
    w('oEditor.Subtract(["NAME:Selections", "Blank Parts:=", "PCB", '
      '"Tool Parts:=", "%s"],' % ",".join(wd.name for wd in plan.windings))
    w('    ["NAME:SubtractParameters", "KeepOriginals:=", True])')
    w("")
    w("# region, excitations, inductance matrix, magnetostatic setup")
    _write_maxwell_region(w)
    w('oModule = oDesign.GetModule("BoundarySetup")')
    w("# STRANDED sources: matrix setup rejects solid sheet sources")
    w("# ('invalid source for matrix setup'); at DC the distribution is")
    w("# uniform anyway, so the L matrix is unaffected.")
    for wd in plan.windings:
        w('oModule.AssignCurrent(["NAME:Cur_%s", "Objects:=", '
          '["ISECT_%s"], "Current:=", "1A", "IsSolid:=", False, '
          '"Point out of terminal:=", False])' % (wd.name, wd.name))
    # v7.10.1: the sign note follows the sheets. A sheet in the upper half of the ring
    # stands for clockwise current, one in the lower half for counter-clockwise.
    halves = {wd.name: bool(np.sin(np.radians(axis_of[wd.name])) >= 0) for wd in plan.windings}
    apart = (len({halves[wd.name] for wd in plan.of_role("primary")}) == 1
             and len({halves[wd.name] for wd in plan.of_role("secondary")}) <= 1
             and (len(set(halves.values())) == 2 or len(plan.windings) == 1))
    if apart:                                    # the toolkit's own axes: text as before
        w("# NOTE on signs: the two sheet references encode opposite loop")
        w("# circulations (opposite ring sides), so the reported mutual will")
        w("# be NEGATIVE (~-52 uH class); |M| and |k| are the comparison")
        w("# targets - the sign is reference convention, not physics.")
    else:
        w("# NOTE on signs: a sheet in the upper half of the ring stands for")
        w("# clockwise current, one in the lower half for counter-clockwise")
        w("# (%s)." % ", ".join("%s %s" % (wd.name, "upper" if halves[wd.name] else "lower")
                                for wd in plan.windings))
        w("# The mutual of two windings in the same half is reported POSITIVE,")
        w("# across the halves NEGATIVE; |M| and |k| are the comparison targets -")
        w("# the sign is reference convention, not physics.")
    entries = ", ".join('["NAME:MatrixEntry", "Source:=", "Cur_%s", '
                        '"NumberOfTurns:=", "1"]' % wd.name
                        for wd in plan.windings)
    w('oParam = oDesign.GetModule("MaxwellParameterSetup")')
    w('oParam.AssignMatrix(["NAME:Matrix1", ["NAME:MatrixEntry", %s], '
      '["NAME:MatrixGroup"]])' % entries)
    w('oAnalysis = oDesign.GetModule("AnalysisSetup")')
    w('oAnalysis.InsertSetup("Magnetostatic", ["NAME:Setup1", '
      '"Enabled:=", True, "MaximumPasses:=", 15, "MinimumPasses:=", 2, '
      '"MinimumConvergedPasses:=", 1, "PercentRefinement:=", 30, '
      '"SolveFieldOnly:=", False, "PercentError:=", 0.4, '
      '"SolveMatrixAtLast:=", True, "UseIterativeSolver:=", False, '
      '"RelativeResidual:=", 1e-06, "NonLinearResidual:=", 0.001])')
    w("# === MAXWELL-EXCITATION-END ===")
    w("")
    w("oProject.Save()")
    w("# STEP export of the full assembly (guarded: if this call signature")
    w("# differs on your AEDT version, use Modeler > Export... manually)")
    w("try:")
    w('    step_path = oProject.GetPath() + "/%s.step"' % design_name)
    w('    oEditor.Export(["NAME:ExportParameters",')
    w('        "AllowRegionDependentPartSelectionForPMLCreation:=", False,')
    w('        "AllowRegionSelectionForPMLCreation:=", False,')
    w('        "Selections:=", "", "File Name:=", step_path,')
    w('        "Major Version:=", -1, "Minor Version:=", -1])')
    w("except Exception:")
    w("    pass")
    w('# Model is solve-ready: cores, region, 1A excitations, matrix and')
    w('# setup are all created above. Terminal via angles for reference:')
    for v in vias:
        if v.kind != "link":
            w("#   %s %s terminal via at angle %.3f deg"
              % (v.winding, v.kind.upper(), v.angle_deg))

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    return path


# ------------------------------------------------------------------------------
# 9. DC RESISTANCE (analytic annulus formulas + exact-geometry field solve)
# ------------------------------------------------------------------------------

RHO_CU_20C = 1.724e-5     # copper resistivity, ohm*mm, at 20 degC
ALPHA_CU = 0.00393        # temperature coefficient, 1/K


def _rho_cu(temp_C: float) -> float:
    rho = RHO_CU_20C * (1.0 + ALPHA_CU * (temp_C - 20.0))
    if not np.isfinite(rho) or rho <= 0:
        raise ValueError("temperature is outside the positive-resistivity copper model")
    return rho


def turn_dcr_analytic(d: Derived, cu_weight: str, temp_C: float = 20.0) -> dict:
    """Analytic per-turn DCR estimates (ohm).

    'classic': the textbook single-turn annular ring with an infinitesimal
    radial slit - the radial shells integrate to
        R0 = 2*pi*rho / (t * ln(r_out / r_in))
    i.e. 2*pi/ln(ro/ri) squares of sheet resistance.

    'refined': crude corrections for the real shape -
      - annular sweep reduced to the angle between the tab junction centers
        on the outer radius (the tabs, not the annulus, carry those degrees)
      - plus two tab runs from the outer radius to the via centers, treated
        as straight strips of the tab width
      - plus a rough circular-contact spreading term at each via barrel.
    The FDM solve (turn_dcr_fdm) is the reference; this exists to show how
    far simple corrections get you.
    """
    rho = _rho_cu(temp_C)
    t = CU_WEIGHTS_UM[cu_weight] / 1000.0
    rs = rho / t                                   # sheet resistance, ohm/sq
    lnr = np.log(d.r_out_win / d.r_in_win)
    classic = 2 * np.pi * rs / lnr

    th_c = 0.5 * (np.arcsin(d.half_slit / d.r_out_win)
                  + np.arcsin(min(d.x_tab / d.r_out_win, 1.0)))
    sweep = 2 * np.pi - 2 * th_c
    w_tab = d.x_tab - d.half_slit
    via_ring_r = float(np.hypot(d.half_slit + d.r_cap, d.y_tab_top - d.r_cap))
    L_tab = via_ring_r - d.r_out_win
    rc = 0.85 * d.r_cap                            # via barrel radius
    refined = (rs * sweep / lnr
               + 2 * rs * L_tab / w_tab
               + 2 * rs / (2 * np.pi) * np.log(w_tab / (2 * rc)))
    return {"classic": classic, "refined": refined, "sheet_ohm_sq": rs,
            "squares_classic": 2 * np.pi / lnr, "sweep_deg": np.degrees(sweep)}


def _polygon_grid_mask(polygon, xs, ys):
    """Rasterize a closed outline at grid centers on ascending x/y axes.

    Between each pair of scanline crossings the centers are interior.
    Defer exact-edge ties to Matplotlib to preserve the existing numerical
    convention, including its winding-direction-dependent boundary result.
    """
    from matplotlib.path import Path as MplPath

    x0, y0 = polygon.T
    x1, y1 = np.roll(polygon, -1, axis=0).T
    horizontal = y0[y0 == y1]
    tol = 16 * np.finfo(float).eps * max(1.0, np.abs(polygon).max())
    mask = np.zeros((len(ys), len(xs)), dtype=bool)
    edge_rows, edge_cols = [], []
    for row, y in enumerate(ys):
        # Centers on a horizontal segment can lie on an entire interval.
        if np.any(np.abs(horizontal - y) <= tol):
            edge_rows.extend([row] * len(xs))
            edge_cols.extend(range(len(xs)))
            continue
        edges = (y0 > y) != (y1 > y)
        t = (y - y0[edges]) / (y1[edges] - y0[edges])
        hits = np.sort(x0[edges] + t * (x1[edges] - x0[edges]))
        cuts = np.searchsorted(xs, hits)
        for left, right in zip(cuts[::2], cuts[1::2]):
            mask[row, left:right] = True
        # A vertex at a local y-maximum may have no crossing on this row.
        # Recheck it alongside intersections that round onto a grid center.
        ties = np.concatenate((hits, x0[np.abs(y0 - y) <= tol]))
        starts = np.searchsorted(xs, ties - tol)
        stops = np.searchsorted(xs, ties + tol, side="right")
        for start, stop in zip(starts, stops):
            edge_rows.extend([row] * (stop - start))
            edge_cols.extend(range(start, stop))
    if edge_rows:
        points = np.column_stack((xs[edge_cols], ys[edge_rows]))
        mask[edge_rows, edge_cols] = MplPath(polygon).contains_points(points)
    return mask


def _solve_sheet_laplace(poly_xy: np.ndarray, contact1, contact2,
                         sigma_s: float, grid_mm: float, *, center_slit=False):
    """FDM Laplace solve of sheet conduction on a polygon.

    contact1/contact2: equipotential regions at V=1 / V=0, given either
    as a disk tuple (cx, cy, r) or as a callable f(X, Y) -> bool mask.
    Insulating (Neumann) everywhere else on the boundary. Returns
    (R_ohm, fields dict). Bond conductance on a square grid = sigma_s.
    Uses scipy's direct/iterative solvers when available; otherwise falls
    back to a built-in numpy conjugate-gradient solve (same answer, a few
    times slower) - scipy is recommended but NOT required.
    """
    try:
        import scipy.sparse as sp
        import scipy.sparse.linalg as spla
        have_scipy = True
    except ImportError:
        have_scipy = False   # pure-numpy CG fallback below (slower but
                             # dependency-free; validated to match scipy)

    pad = 3 * grid_mm
    xmin, ymin = poly_xy.min(axis=0) - pad
    xmax, ymax = poly_xy.max(axis=0) + pad
    if center_slit:
        # With a slit narrower than a cell, the default grid may sample
        # copper on adjacent nodes across the slit, shorting the two ends.
        # Put an insulating column at the centerline of the unrotated turn.
        half = int(np.ceil(max(abs(xmin), abs(xmax)) / grid_mm))
        xs = np.arange(-half, half + 1) * grid_mm
    else:
        xs = np.arange(xmin, xmax + grid_mm / 2, grid_mm)
    ys = np.arange(ymin, ymax + grid_mm / 2, grid_mm)
    X, Y = np.meshgrid(xs, ys)
    mask = _polygon_grid_mask(poly_xy, xs, ys)

    def disk(c):
        if callable(c):
            return mask & c(X, Y)
        cx, cy, r = c
        return mask & ((X - cx) ** 2 + (Y - cy) ** 2 <= r ** 2)

    c1, c2 = disk(contact1), disk(contact2)
    if not c1.any() or not c2.any():
        raise ValueError("contact disk contains no grid nodes; refine grid")
    act = mask & ~c1 & ~c2
    n = int(act.sum())
    idx = np.full(mask.shape, -1, dtype=np.int64)
    idx[act] = np.arange(n)

    diag = np.zeros(n)
    b = np.zeros(n)
    rows, cols, vals = [], [], []
    P = lambda a: np.pad(a, 1, constant_values=False)
    act_p, c1_p, mask_p = P(act), P(c1), P(mask)
    idx_p = np.pad(idx, 1, constant_values=-1)
    ii = idx_p[1:-1, 1:-1][act]                     # row index of each active
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nb_act = act_p[1 + dy:act_p.shape[0] - 1 + dy,
                       1 + dx:act_p.shape[1] - 1 + dx][act]
        nb_c1 = c1_p[1 + dy:c1_p.shape[0] - 1 + dy,
                     1 + dx:c1_p.shape[1] - 1 + dx][act]
        nb_in = mask_p[1 + dy:mask_p.shape[0] - 1 + dy,
                       1 + dx:mask_p.shape[1] - 1 + dx][act]
        nb_idx = idx_p[1 + dy:idx_p.shape[0] - 1 + dy,
                       1 + dx:idx_p.shape[1] - 1 + dx][act]
        diag += nb_in                                # any in-mask neighbor
        b += nb_c1                                   # V=1 contact source
        m = nb_act
        rows.append(ii[m]); cols.append(nb_idx[m])
        vals.append(-np.ones(int(m.sum())))
    if have_scipy:
        A = sp.coo_matrix((np.concatenate(vals + [diag]),
                           (np.concatenate(rows + [ii]),
                            np.concatenate(cols + [ii]))),
                          shape=(n, n)).tocsr()
        if n <= 400_000:
            phi_act = spla.spsolve(A, b)
        else:
            M = sp.diags(1.0 / A.diagonal())
            phi_act, info = spla.cg(A, b, M=M, rtol=1e-10, maxiter=20000)
            if info != 0:
                raise RuntimeError("CG did not converge (info=%d)" % info)
    else:
        # ---- numpy-only Jacobi-preconditioned CG on the grid ----
        # operator: (A x)_cell = deg*x - sum of ACTIVE neighbors; Dirichlet
        # contacts enter through deg (diag) and b, exactly as assembled.
        def nb_sum(a):
            ap = np.pad(a, 1)
            return (ap[2:, 1:-1] + ap[:-2, 1:-1]
                    + ap[1:-1, 2:] + ap[1:-1, :-2])
        deg_g = nb_sum(mask.astype(float))
        deg_g[~act] = 1.0                     # avoid /0 off the domain
        b_g = nb_sum(c1.astype(float))
        b_g[~act] = 0.0

        def matvec(x):
            y = deg_g * x - nb_sum(x)
            y[~act] = 0.0
            return y

        x = np.zeros(mask.shape)
        r = b_g - matvec(x)
        z = r / deg_g
        p = z.copy()
        rz = float(np.sum(r * z))
        b_norm = float(np.sqrt(np.sum(b_g * b_g))) or 1.0
        for _ in range(60000):
            Ap = matvec(p)
            alpha = rz / float(np.sum(p * Ap))
            x += alpha * p
            r -= alpha * Ap
            if np.sqrt(np.sum(r * r)) < 1e-10 * b_norm:
                break
            z = r / deg_g
            rz_new = float(np.sum(r * z))
            p = z + (rz_new / rz) * p
            rz = rz_new
        else:
            raise RuntimeError("numpy CG did not converge; install scipy "
                               "for the direct solver (pip install scipy)")
        phi_act = x[act]

    phi = np.full(mask.shape, np.nan)
    phi[act] = phi_act
    phi[c1] = 1.0
    phi[c2] = 0.0

    # dissipated power for V = 1: sum sigma_s * dphi^2 over in-mask bonds
    S = 0.0
    ph = np.where(mask, phi, np.nan)
    for dphi in (np.diff(ph, axis=0), np.diff(ph, axis=1)):
        S += np.nansum(dphi ** 2)
    if not np.isfinite(phi_act).all() or not np.isfinite(S) or S <= 0:
        raise ValueError("sheet solution has disconnected copper or unresolved contacts")
    R = 1.0 / (sigma_s * S)

    # sheet current magnitude K = sigma_s * |grad phi| (A/mm at V=1),
    # from forward differences mapped back onto cell centers
    Kx = -np.diff(ph, axis=1) / grid_mm
    Ky = -np.diff(ph, axis=0) / grid_mm
    gx = np.zeros(mask.shape); gy = np.zeros(mask.shape)
    gx[:, :-1] = np.nan_to_num(Kx); gy[:-1, :] = np.nan_to_num(Ky)
    Kmag = np.full(mask.shape, np.nan)
    Kmag[mask] = (sigma_s * np.hypot(gx, gy))[mask]
    half_cell = grid_mm / 2
    extent = (xs[0] - half_cell, xs[-1] + half_cell,
              ys[0] - half_cell, ys[-1] + half_cell)
    fields = {"phi": phi, "K": Kmag, "extent": extent,
              "mask": mask, "n_unknowns": n, "V_total_current": sigma_s * S}
    return R, fields


@lru_cache(maxsize=2)
def _unit_sheet_solution(geometry, grid_mm):
    """Cache unit sheet conductance solutions for the two most recent geometries."""
    d = Derived(*geometry)
    cx, cy = d.half_slit + d.r_cap, d.y_tab_top - d.r_cap
    rc = 0.85 * d.r_cap
    return _solve_sheet_laplace(build_outline(d), (cx, cy, rc), (-cx, cy, rc),
                                sigma_s=1.0, grid_mm=grid_mm,
                                center_slit=2*d.half_slit <= grid_mm*(1 + 1e-10))


def turn_dcr_fdm(d: Derived, cu_weight: str, temp_C: float = 20.0,
                 grid_mm: float = 0.05, return_fields: bool = False):
    """Per-turn DCR (ohm) with equipotential circular landing-site contacts.

    Geometry fixes the normalized potential. At fixed 1 V the sheet current
    scales with thickness/resistivity and the resistance with its reciprocal.
    Returned arrays belong to the caller so edits cannot change later solves.
    """
    if not np.isfinite(grid_mm) or grid_mm <= 0:
        raise ValueError("FDM grid spacing must be finite and positive")
    rho = _rho_cu(temp_C)
    if not np.isfinite(rho) or rho <= 0:
        raise ValueError("copper temperature gives invalid resistivity")
    sigma = (CU_WEIGHTS_UM[cu_weight] / 1000.0) / rho
    r_unit, unit = _unit_sheet_solution(astuple(d), grid_mm)
    resistance = r_unit / sigma
    if not return_fields:
        return resistance
    fields = dict(unit, phi=unit["phi"].copy(), mask=unit["mask"].copy(),
                  K=unit["K"] * sigma,
                  V_total_current=unit["V_total_current"] * sigma)
    return resistance, fields


def _link_via_ohm_per_mm(d: Derived, rc: float, temp_C: float, plating_um=None,
                         *, apply_entry_factor=True) -> float:
    """Axial resistance of a via cluster in Ω/mm; optionally apply the legacy entry correction."""
    if plating_um is not None and (not np.isfinite(plating_um) or plating_um <= 0):
        raise ValueError("Explicit via plating thickness must be finite and positive.")
    if plating_um is not None:               # legacy explicit annulus on rc
        area = np.pi * (rc ** 2 - max(rc - plating_um / 1000.0, 0) ** 2)
    elif d.via_drill_mm is not None:
        # v6 real vias: per site, vias_per_site plated barrels; copper
        # section = N * pi * (d*t - t^2). The winding model retains this
        # DC link term at AC; it does not resolve skin/proximity in barrels.
        t_pl = d.via_plating_um / 1000.0
        area = d.vias_per_site * np.pi * (d.via_drill_mm * t_pl - t_pl ** 2)
        # VIA_ENTRY_FACTOR (FEA-calibrated 2026-07-30): the plated-vs-
        # solid A/B at 50 kHz (where only DC-class effects exist)
        # measured the real via-system cost at 1.88x (secondary) and
        # 2.03x (primary) the uniform-barrel value - two windings with
        # different currents and via counts agreeing on ~1.9. It lumps
        # pad-to-wall entry constriction, cap spreading resistance, and
        # the terminal barrels the link-only model excludes.
        if apply_entry_factor:
            area /= VIA_ENTRY_FACTOR
    else:                                    # pre-v6 solid cylinders
        area = np.pi * rc ** 2
    return _rho_cu(temp_C) / area


def winding_dcr(d: Derived, plan: WindingPlan, stack: Stackup,
                temp_C: float = 20.0, grid_mm: float = 0.05,
                plating_um: float = None, R_turn: float = None) -> dict:
    """Total DC resistance per winding (ohm), 3D-model consistent.

    R_winding = n_turns * R_turn(FDM) + sum of link-via barrel resistances.
    Link resistance integrates the squared normalized barrel current
    between the actual layer taps, assuming equal current in parallel sheets.
    Vias (v6): clusters of vias_per_site plated barrels per site
    (via_drill_mm / via_plating_um from Margins), matching the emitted
    3D geometry. via_drill_mm=None restores the pre-v6 solid cylinders;
    an explicit plating_um argument keeps its legacy meaning (annulus of
    that wall on the solid radius). Terminal vias are EXCLUDED - they
    belong to the external interconnect.
    AC resistance at converter frequency will be far higher (skin/proximity);
    this is the DC baseline only.
    """
    if R_turn is not None and (not np.isfinite(R_turn) or R_turn <= 0):
        raise ValueError("Single-turn DC resistance must be finite and positive.")
    placements, _, meta = assemble_stack3d(d, plan, stack)
    via_ohm_per_mm = _link_via_ohm_per_mm(d, meta["via_cyl_r"], temp_C, plating_um)
    if R_turn is None:
        R_turn = turn_dcr_fdm(d, stack.cu_weight, temp_C, grid_mm)
    out = {"R_turn": R_turn, "temp_C": temp_C, "windings": {}}
    for wd in plan.windings:
        zs = {}
        for pl in placements:
            if pl.winding == wd.name:
                zs.setdefault(pl.turn, []).append(pl.z_mm)
        # With equal sheet currents, a link barrel carries the running
        # sum of currents injected/withdrawn at its layer taps. Integrate
        # I_segment^2 * R_segment at unit winding current. Centroid distance
        # misses dissipation when the two parallel groups overlap in z.
        links = []
        for k in range(1, wd.turns):
            taps = sorted([(z, 1) for z in zs[k]] + [(z, -1) for z in zs[k + 1]])
            carrying = 0
            length_equiv = 0.0
            for (z, step), (z_next, _) in zip(taps, taps[1:]):
                carrying += step
                length_equiv += (carrying / wd.parallel) ** 2 * (z_next - z)
            links.append(length_equiv)
        R_vias = via_ohm_per_mm * sum(links)
        R_series = wd.turns * R_turn / wd.parallel
        out["windings"][wd.name] = {
            "turns": wd.turns, "parallel": wd.parallel,
            "R_turns": R_series,
            "R_link_vias": R_vias, "n_link_vias": len(links),
            "R_total": R_series + R_vias}
    return out


def render_dcr_fig(fig, d: Derived, plan: WindingPlan, stack: Stackup,
                   temp_C: float = 20.0, grid_mm: float = 0.05) -> dict:
    """STANDARD DELIVERABLE: DC-resistance report figure.

    Left: solved potential on the exact coil polygon (via barrels as
    contacts). Right: sheet current density |K| normalized to 1 A of turn
    current - shows the crowding at the inner radius and around the slit
    that the classic ring formula misses. Returns the winding_dcr dict.
    """
    R_turn, fields = turn_dcr_fdm(d, stack.cu_weight, temp_C, grid_mm,
                                  return_fields=True)
    res = winding_dcr(d, plan, stack, temp_C, grid_mm, R_turn=R_turn)
    an = turn_dcr_analytic(d, stack.cu_weight, temp_C)
    I_1V = fields["V_total_current"]
    t = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0

    ax1, ax2 = fig.subplots(1, 2)
    ext = fields["extent"]
    im1 = ax1.imshow(fields["phi"], origin="lower", extent=ext,
                     cmap="viridis")
    fig.colorbar(im1, ax=ax1, shrink=0.75, label="potential (V=1 drive)")
    ax1.set_title("potential", fontsize=10)
    K1A = fields["K"] / I_1V
    im2 = ax2.imshow(K1A, origin="lower", extent=ext, cmap="inferno")
    fig.colorbar(im2, ax=ax2, shrink=0.75, label="|K| (A/mm) at I = 1 A")
    pk = np.nanmax(K1A)
    ax2.set_title("sheet current density  (peak %.2f A/mm -> "
                  "J = %.1f A/mm2 per amp)" % (pk, pk / t), fontsize=10)
    for ax in (ax1, ax2):
        ax.set_aspect("equal"); ax.set_xlabel("mm"); ax.set_ylabel("mm")

    lines = ["R_turn (FDM, exact shape) = %.4f mohm at %.0f C   |   "
             "classic ring %.4f   refined analytic %.4f"
             % (R_turn * 1e3, temp_C, an["classic"] * 1e3,
                an["refined"] * 1e3)]
    for name, r in res["windings"].items():
        lines.append("%s: %d turns -> %.4f mohm  (+ %d link vias, "
                     "%.1f uohm)" % (name, r["turns"], r["R_total"] * 1e3,
                                     r["n_link_vias"],
                                     r["R_link_vias"] * 1e6))
    fig.suptitle("DC resistance - " + "     ".join(lines), fontsize=9)
    return res


# ------------------------------------------------------------------------------
# 10. AC RESISTANCE (skin + proximity via per-layer Dowell / Ferreira method)
# ------------------------------------------------------------------------------

MU0 = 4e-7 * np.pi     # H/m


def skin_depth_mm(f_hz: float, temp_C: float = 20.0) -> float:
    """Copper skin depth in mm: delta = sqrt(rho / (pi * f * mu0))."""
    if not np.isfinite(f_hz) or f_hz <= 0:
        raise ValueError("frequency must be finite and positive")
    rho_ohm_m = _rho_cu(temp_C) * 1e-3          # ohm*mm -> ohm*m
    return np.sqrt(rho_ohm_m / (np.pi * f_hz * MU0)) * 1e3


def _dowell_coefficients(phi: float) -> tuple:
    """Stable skin and proximity coefficients for RMS layer-power evaluation."""
    if not np.isfinite(phi) or phi < 0:
        raise ValueError("Dowell thickness parameter must be finite and nonnegative")
    if phi < 0.01:
        # The direct expressions subtract nearly identical values at low f.
        return 1 + phi**4 / 180, phi**4 / 12
    if phi > 50:
        return phi / 2, phi / 2
    skin = phi / 2 * (np.sinh(phi) + np.sin(phi)) / (np.cosh(phi) - np.cos(phi))
    proximity = phi / 2 * (np.sinh(phi) - np.sin(phi)) / (np.cosh(phi) + np.cos(phi))
    return skin, proximity


def dowell_Fr(phi: float, m: float) -> float:
    """Dowell foil factor for a layer with nonzero transport current."""
    skin, proximity = _dowell_coefficients(phi)
    return skin + proximity * abs(2 * m - 1) ** 2


def default_winding_currents(plan: WindingPlan) -> dict:
    """Per-turn currents for the MMF profile, per unit primary current.

    All primaries carry +1. All secondaries carry the same current
    -sum(Np)/sum(Ns), which balances total ampere-turns (magnetizing
    current neglected). Override by passing winding_currents explicitly to
    ac_resistance() for asymmetric loading.
    """
    np_tot = sum(w.turns for w in plan.windings if w.role == "primary")
    ns_tot = sum(w.turns for w in plan.windings if w.role == "secondary")
    out = {}
    for w in plan.windings:
        out[w.name] = 1.0 if w.role == "primary" else -np_tot / ns_tot
    return out


def mmf_return_above(stack: Stackup, core: CoreDims = None, gap_mm: float = 0.0,
                     t_adh_um: float = 0.0, mat: dict = None,
                     pcb_bottom_clearance_mm: float = None,
                     mating: str = "catalog") -> dict:
    """Where the core takes up a NET winding MMF, seen from each copper layer.

    v7.9.1. A balanced set of currents leaves nothing for the core and the
    window field is the staircase alone. A net MMF F_net (an inductor, a
    flyback's magnetizing current, one winding driven with the others open)
    is dropped along the core's own path: across the center-post gap and the
    mating joint, and along the ferrite. Ampere's law through the window at
    a layer then gives

        F(layer) = F_staircase(layer) - F_net * above(layer)

    with above the share of the core's reluctance that lies above that
    layer, and F_staircase counted from the top as layer_mmf_profile() does.

      joint  the gap, the bondline and the lapped interface the catalog A_L
             implies. Twin halves (ER+ER, EQ+EQ): at the mating plane, the
             middle of the window. Half plus plate (ER+I, EQ+I): under the
             plate, the top of the window. A layer below the joint has all
             of it above, one that straddles it has half.
      core   the ferrite's own reluctance, spread along its path length:
             the two back plates share what is not in the window height,
             and the post and legs rise in proportion to height.

    The shares come from the reluctance chain when mat is given. Without a
    material the joint takes everything when a gap or bondline is entered
    and nothing otherwise. The board sits centered in the window unless
    pcb_bottom_clearance_mm says where it is.

    mating (v7.10.0) is resolve_A_L_nH()'s: "catalog" gives the joint the
    reluctance the vendor's A_L implies, the design value; "ideal" is the
    set with its faces touching, what a field model draws, where only a
    gap or bondline that is entered makes a joint.

    One-dimensional, like the staircase: the field that leaves a gap
    sideways and crosses the copper (gap-fringe loss) is not in it.
    Returns {"above": [one value per layer, top first], "joint_share",
    "core_share", "joint_depth_mm", "top_clearance_mm", "basis"}.
    """
    if core is None:
        core = CoreDims()
    validate_center_gap(core, gap_mm)
    if not np.isfinite(t_adh_um) or t_adh_um < 0:
        raise ValueError("bondline must be finite and nonnegative")
    if mating not in ("catalog", "ideal"):
        raise ValueError("mating must be 'catalog' or 'ideal'")
    n = len(stack.layer_windings)
    t = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0
    pitch = t + stack.dielectric_mm
    height = stack_height_mm(n, stack.cu_weight, stack.dielectric_mm)
    window = core.window_total_nom
    if pcb_bottom_clearance_mm is None:
        top = (window - height) / 2.0
    else:
        if not np.isfinite(pcb_bottom_clearance_mm):
            raise ValueError("PCB bottom clearance must be finite")
        top = window - height - pcb_bottom_clearance_mm
        if min(pcb_bottom_clearance_mm, top) < -1e-9:
            raise ValueError("PCB bottom clearance and board thickness must fit in the core window.")
    twin = core.wound_halves == 2
    joint_depth = core.window_h_nom if twin else 0.0
    if mat is not None and mat.get("mu_i"):
        total = 1.0 / (resolve_A_L_nH(mat, core, gap_mm, t_adh_um, mating=mating) * 1e-9)
        ferrite = core.l_e_mm * 1e-3 / (MU0 * mat["mu_i"] * core.A_e_mm2 * 1e-6)
        core_share = float(min(1.0, ferrite / total))
        basis = "reluctance chain"
    else:
        core_share = 0.0 if (gap_mm > 0 or t_adh_um > 0) else 1.0
        basis = "no material given: " + ("joint only" if core_share == 0 else "ferrite only")
    joint_share = 1.0 - core_share
    in_window = min(1.0, 2.0 * window / core.l_e_mm)
    above = []
    for k in range(n):
        depth = top + k * pitch + t / 2.0            # layer mid-plane below the window ceiling
        ferrite_above = (1.0 - in_window) / 2.0 + in_window * min(1.0, max(0.0, depth / window))
        joint_above = min(1.0, max(0.0, (depth - joint_depth) / t + 0.5))
        above.append(core_share * ferrite_above + joint_share * joint_above)
    return {"above": above, "joint_share": joint_share, "core_share": core_share,
            "joint_depth_mm": joint_depth, "top_clearance_mm": top,
            "assembly": core.assembly_type, "basis": basis}


def layer_mmf_profile(plan: WindingPlan, stack: Stackup,
                      winding_currents: dict = None, above=None) -> list:
    """Walk the stack in physical order and build the MMF staircase.

    Returns one dict per layer: winding, current I, MMF below F0 and above
    Fh (in units of primary per-turn current), and the Dowell position
    ratio m = Fh / (Fh - F0). With balanced currents traversal direction
    does not matter (F_R is symmetric under m -> 1-m).

    above=None counts the MMF from zero at the top face, as every version
    did. With a net MMF that puts the whole core drop below the stack, and
    mirroring the stack changes the answer. above = one share per layer
    (mmf_return_above()["above"]) moves each layer by -F_net*above: the
    core then takes the net MMF where its gap and its ferrite are (v7.9.1).
    Balanced currents give the same staircase either way.
    """
    cur = default_winding_currents(plan) if winding_currents is None else winding_currents
    if any(w.name not in cur or not np.isfinite(cur[w.name]) for w in plan.windings):
        raise ValueError("provide one finite signed current for every winding")
    if above is not None:
        _validate_mmf_shares(above, stack)
    par = {w.name: w.parallel for w in plan.windings}
    F = 0.0
    prof = []
    for name in stack.layer_windings:
        if name == BLANK_LAYER:          # v7.0: blank = flat MMF step
            prof.append({"winding": name, "I": 0.0, "F0": F, "Fh": F,
                         "m": float("nan")})
            continue
        I = cur[name] / par[name]        # equal split across parallel layers
        F0, F = F, F + I
        prof.append({"winding": name, "I": I, "F0": F0, "Fh": F,
                     "m": (F / I) if I else float("nan")})
    # A balanced set leaves rounding dust for a net MMF: not something to return.
    carried = sum(abs(layer["I"]) for layer in prof)
    if above is not None and abs(F) > 1e-12 * carried:
        net = F
        for layer, share in zip(prof, above):
            layer["F0"] -= net * share
            layer["Fh"] -= net * share
            layer["above"] = float(share)
            if layer["I"]:
                layer["m"] = layer["Fh"] / layer["I"]
    return prof


def ac_resistance(d: Derived, plan: WindingPlan, stack: Stackup, f_hz: float,
                  temp_C: float = 20.0, core: CoreDims = None,
                  porosity: bool = True, winding_currents: dict = None,
                  R_turn_dc: float = None, grid_mm: float = 0.05,
                  gap_mm: float = None, t_adh_um: float = 0.0, mat: dict = None,
                  pcb_bottom_clearance_mm: float = None,
                  mmf_return="core") -> dict:
    """Skin + proximity AC resistance per winding at frequency f_hz.

    v7.9.1, net ampere-turns: mmf_return="core" (default) lets the core
    take a net MMF where its gap and ferrite are (mmf_return_above(), from
    core, gap_mm, t_adh_um, mat and the board position), so an inductor,
    an open winding or an unbalanced current set no longer depends on
    which way up the stack is listed. mmf_return="face" is the earlier
    rule, MMF counted from zero at the top face. A list of shares, one per
    layer, is used as given. Balanced currents are unaffected. Gap-fringe
    loss is outside this model either way.

    Signed or complex RMS currents are split equally across parallel sheets.
    R_AC is total winding heat divided by squared winding current magnitude,
    including link-via heat. R_turn_DC is the exact-geometry FDM
    value unless supplied. phi = (t_cu/delta) * sqrt(eta) with the Dowell
    porosity factor eta = track width / core window breadth when
    porosity=True.

    1D-method caveats (why Maxwell will differ somewhat): assumes the field
    is parallel to the layers and uniform along the turn - tab regions,
    slit fringing and radial-edge effects are not captured; vias are added
    at their DC value. Expect FEA a bit higher, typically O(10%) at
    moderate phi for well-interleaved planar stacks.
    
    FEA-VALIDATED CAVEAT (Maxwell eddy, ER23 single-turn-per-layer,
    2 oz / 0.2 mm interleaved stack, phi ~ 0.55): the 1D Dowell model
    below matched the balanced FEA at DC to <1%%, but at 350 kHz the
    measured 3D winding resistance exceeded it by ~28%% (primary) and
    ~21%% (secondary) - slit-tip/tab current crowding and annulus edge
    effects that a 1D layer model homogenizes away. For loss budgeting,
    apply operating_point(..., acr_3d_factor=1.25) or similar.
    """
    if core is None:
        core = CoreDims()
    t = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0
    delta = skin_depth_mm(f_hz, temp_C)
    eta = ((d.r_out_win - d.r_in_win)
           / ((core.dout_nom - core.din_nom) / 2)) if porosity else 1.0
    phi = (t / delta) * np.sqrt(eta)
    if R_turn_dc is None:
        R_turn_dc = turn_dcr_fdm(d, stack.cu_weight, temp_C, grid_mm)
    dc = winding_dcr(d, plan, stack, temp_C, grid_mm, R_turn=R_turn_dc)
    returned, above = _mmf_return_shares(mmf_return, stack, core, gap_mm, t_adh_um,
                                         mat, pcb_bottom_clearance_mm)
    prof = layer_mmf_profile(plan, stack, winding_currents, above=above)

    out = {"f_hz": f_hz, "delta_mm": delta, "phi": phi, "eta": eta,
           "R_turn_dc": R_turn_dc, "profile": prof, "windings": {},
           "mmf_return": returned}
    turns_by_layer = stack.turns_map(plan)
    skin, proximity = _dowell_coefficients(phi)
    for wd in plan.windings:
        frs, by_turn_m = [], {}
        loss = 0.0
        for i, layer in enumerate(prof):
            if layer["winding"] != wd.name:
                continue
            current = layer["I"]
            # Valid even for an open winding: surrounding MMF can drive
            # eddy loss while the net transport current is zero.
            layer_loss = R_turn_dc * (skin * abs(current)**2
                                      + proximity * abs(layer["F0"] + layer["Fh"])**2)
            loss += layer_loss
            layer["P_W"] = layer_loss
            layer["Fr"] = dowell_Fr(phi, layer["m"]) if current else None
            frs.append(layer["Fr"])
            if current:
                by_turn_m.setdefault(turns_by_layer[i], []).append(layer["m"])
        # Spread of the layer positions is a distance, including for phasors.
        dm = max((abs(a - b) for v in by_turn_m.values()
                  for k, a in enumerate(v) for b in v[:k]), default=0.0)
        current = next(layer["I"] for layer in prof if layer["winding"] == wd.name) * wd.parallel
        R_dc_tot = dc["windings"][wd.name]["R_total"]
        loss += abs(current)**2 * dc["windings"][wd.name]["R_link_vias"]
        R_eff = loss / abs(current)**2 if current else None
        out["windings"][wd.name] = {
            "R_dc": R_dc_tot, "R_ac": R_eff, "P_cu_W": loss,
            "Fr_eff": R_eff / R_dc_tot if current else None,
            "Fr_layers": frs, "parallel_delta_m": dm,
            "circulating_risk": (None if dm < 1e-9 else
                "Paralleled sheets occupy different MMF positions "
                "(delta m %.2f). Check current sharing in an eddy-current solve."
                % dm)}
    return out


def ac_resistance_spectrum(d: Derived, plan: WindingPlan, stack: Stackup,
                           f0_hz: float, harmonics: dict,
                           temp_C: float = 20.0, **kw) -> dict:
    """Effective AC resistance for a harmonic current spectrum.

    Harmonics map order to RMS amperes on the first primary winding, with
    order zero for DC. All windings share the same waveform shape and fixed
    signed current ratios (default ampere-turn balance or winding_currents).
    Returns R_eff weighted by squared amplitudes and actual watts per winding.
    For winding-specific harmonic phases, use the resistance matrix per harmonic.
    """
    if not np.isfinite(f0_hz) or f0_hz <= 0:
        raise ValueError("fundamental frequency must be finite and positive")
    if not harmonics or any(not isinstance(n, int) or n < 0
                            or not np.isfinite(amp) or amp < 0 for n, amp in harmonics.items()):
        raise ValueError("harmonics require nonnegative integer orders and finite RMS amplitudes")
    if not any(harmonics.values()):
        raise ValueError("effective resistance requires a nonzero RMS spectrum")
    currents = kw.get("winding_currents")
    if currents is None:
        currents = default_winding_currents(plan)
    if any(w.name not in currents or not np.isfinite(currents[w.name])
           or currents[w.name] == 0 for w in plan.windings):
        raise ValueError("harmonic effective resistance requires a finite nonzero current ratio for every winding")
    primary = next(w.name for w in plan.windings if w.role == "primary")
    R_turn_dc = kw.pop("R_turn_dc", None)
    if R_turn_dc is None:
        R_turn_dc = turn_dcr_fdm(d, stack.cu_weight, temp_C,
                                 kw.get("grid_mm", 0.05))
    acc = {w.name: 0.0 for w in plan.windings}
    Isq = 0.0
    dc = winding_dcr(d, plan, stack, temp_C, R_turn=R_turn_dc)
    for n, In in harmonics.items():
        Isq += In ** 2
        if n == 0:
            for w in plan.windings:
                acc[w.name] += In ** 2 * dc["windings"][w.name]["R_total"]
        else:
            r = ac_resistance(d, plan, stack, n * f0_hz, temp_C,
                              R_turn_dc=R_turn_dc, **kw)
            for w in plan.windings:
                acc[w.name] += In ** 2 * r["windings"][w.name]["R_ac"]
    return {w.name: {"R_eff": acc[w.name] / Isq,
                     "P_loss_W": acc[w.name] * abs(currents[w.name] / currents[primary]) ** 2}
            for w in plan.windings}


# ---- v7.9.1: copper loss for the current WAVEFORM of each winding -------------------
# A winding current is its DC part, which meets the DC resistance, plus
# harmonics of the switching frequency, each of which meets the layer model
# at its own frequency and with its own phase. Putting the whole RMS at the
# switching frequency is right for a sine and for nothing else: it bills the
# DC part of a choke current as AC and leaves out the harmonics of a pulse.

WAVEFORM_SHAPES = ("auto", "pulse", "flyback", "ripple", "sine")
WAVEFORM_F_MAX_HZ = 20e6        # harmonics are summed up to here by default
WAVEFORM_RESOLVED_MIN = 0.95    # below this share of the AC current squared, a lower estimate


def _freq_text(f_hz: float) -> str:
    """12.3 MHz / 350 kHz / 60 Hz, as short as the number allows."""
    for scale, unit in ((1e6, "MHz"), (1e3, "kHz")):
        if f_hz >= scale:
            return "%g %s" % (float("%.3g" % (f_hz / scale)), unit)
    return "%g Hz" % float("%.3g" % f_hz)


def waveform_spectrum(segments, harmonics: int) -> dict:
    """Exact Fourier content of a periodic piecewise-linear waveform.

    segments: (t0, t1, y0, y1) with the period scaled to 1: the value runs
    linearly from y0 at t0 to y1 at t1, and is zero wherever no segment
    is given. Returns the mean, the RMS and c[k-1] for k = 1..harmonics
    with  y(t) = mean + sum 2*Re(c_k * exp(j*2*pi*k*t)), so harmonic k has
    RMS sqrt(2)*|c_k|.
    """
    if not isinstance(harmonics, (int, np.integer)) or harmonics < 0:
        raise ValueError("harmonics must be a nonnegative whole number")
    k = np.arange(1, int(harmonics) + 1)
    w = 2.0 * np.pi * k
    c = np.zeros(len(k), dtype=complex)
    mean = square = last_end = 0.0
    for t0, t1, y0, y1 in sorted(segments, key=lambda seg: seg[0]):
        if not (np.isfinite([t0, t1, y0, y1]).all() and 0.0 <= t0 <= t1 <= 1.0 + 1e-12):
            raise ValueError("waveform segments need 0 <= t0 <= t1 <= 1 and finite values")
        span = t1 - t0
        if span <= 0:
            continue
        if t0 < last_end - 1e-12:
            raise ValueError("Waveform segments cannot overlap within a period.")
        last_end = t1
        # Centered integration avoids subtracting nearly equal endpoint
        # phasors on narrow ramps. The linear term uses d(sin x / x)/dx.
        x = w * span / 2
        sinc = np.sinc(k * span)
        derivative = (np.cos(x) - sinc) / x
        small = abs(x) < .01
        u = x[small]
        derivative[small] = u * (-1/3 + u*u * (1/30 - u*u/840))
        c += span/2 * np.exp(-1j * w * (t0 + t1)/2) * (
            (y0 + y1) * sinc + 1j * (y1 - y0) * derivative)
        mean += span * (y0 + y1) / 2.0
        square += span * (y0 * y0 + y0 * y1 + y1 * y1) / 3.0
    return {"mean": float(mean), "rms": float(np.sqrt(square)), "c": c}


def _harmonic_layer_loss(plan, stack, currents, above, R_turn_dc, skin, proximity) -> dict:
    """Loss (W) in each winding's turn sheets for complex RMS winding
    currents at one frequency: the ac_resistance() layer formula with
    |.|^2 in place of the squares."""
    par = {w.name: w.parallel for w in plan.windings}
    net = sum(w.turns * currents[w.name] for w in plan.windings)
    out = {w.name: 0.0 for w in plan.windings}
    F = 0.0
    for k, name in enumerate(stack.layer_windings):
        if name == BLANK_LAYER:
            continue
        I = currents[name] / par[name]
        F0, F = F, F + I
        shift = net * above[k] if above is not None else 0.0
        out[name] += R_turn_dc * (skin * abs(I) ** 2
                                  + proximity * abs(F0 + F - 2.0 * shift) ** 2)
    return out


def _waveform_tail_loss(plan, stack, segments, spectra, above, R_turn_dc, skin, proximity):
    """Unresolved AC foil loss at fixed Dowell coefficients, excluding vias.

    Each layer's current and field are linear in the simultaneous port
    currents. Two-point Gauss integration over the joint breakpoints is
    exact for their squares. Parseval then isolates the omitted harmonics,
    including proximity heat in a winding that carries no terminal current.
    """
    edges = sorted({0., 1.} | {x for wave in segments.values() for a, b, _, _ in wave
                              for x in (a, b)})
    index = {x: k for k, x in enumerate(edges)}
    dt = np.diff(edges)[:, None]
    t = np.asarray(edges[:-1])[:, None] + dt * (.5 + np.array([-.5, .5]) / np.sqrt(3.))
    time, resolved = {}, {}
    for name, wave in segments.items():
        y = np.zeros_like(t)
        for a, b, lo, hi in wave:
            if b > a:
                span = slice(index[a], index[b])
                y[span] = lo + (hi - lo) * ((t[span] - a) / (b - a))
        time[name] = (y - spectra[name]["mean"]) * np.sqrt(dt / 2.)
        resolved[name] = np.sqrt(2.) * spectra[name]["c"]
    full = _harmonic_layer_loss(plan, stack, time, above, R_turn_dc, skin, proximity)
    inside = _harmonic_layer_loss(plan, stack, resolved, above, R_turn_dc, skin, proximity)
    return {n: max(0., float(np.sum(full[n]) - np.sum(inside[n]))) for n in spectra}


def copper_loss_waveforms(d: Derived, plan: WindingPlan, stack: Stackup,
                          f0_hz: float, waveforms: dict, temp_C: float = 20.0,
                          core: CoreDims = None, harmonics: int = None,
                          R_turn_dc: float = None, porosity: bool = True,
                          gap_mm: float = None, t_adh_um: float = 0.0,
                          mat: dict = None, pcb_bottom_clearance_mm: float = None,
                          mmf_return="core", grid_mm: float = 0.05) -> dict:
    """Copper loss for one periodic current waveform per winding.

    waveforms maps a winding name to its segments (waveform_spectrum());
    a winding left out carries no current. Signs are MMF signs: two
    windings whose currents oppose each other through the window have
    opposite signs at that instant. DC meets the DC resistance (link vias
    included). Harmonic k meets the 1-D layer model at k*f0_hz with every
    winding's own amplitude and phase, so currents that cancel in one part
    of the period and not in another are treated as they are. harmonics =
    None sums up to WAVEFORM_F_MAX_HZ (at least 10, at most 200); a sharp
    edge keeps adding loss beyond any cut-off, more slowly each decade.
    Net ampere-turns return through the core as in ac_resistance().

    Above the cutoff, estimate skin and proximity loss from the omitted
    mean squares of the layer currents and fields. Use current-squared
    weighted Dowell coefficients from the top tenth of the sum, with a
    skin-only floor at the cutoff. This preserves the former weighting
    for proportional pulses. For different pulse shapes it retains the
    cross terms without dividing proximity loss by a near-null current.
    This is a lower estimate within this 1D model.

    Returns per winding I_rms, I_dc, I_ac_rms, R_dc_ohm, P_dc_W, P_ac_W
    (1-D, no 3-D factor, the rest included), P_ac_rest_W (the part of it
    above the cutoff), R_top_ohm (effective tail loss per unresolved A²,
    or the skin and via floor if there is no unresolved terminal current),
    P_W, ac_resolved (the share of the AC current squared that
    the summed harmonics carry) and R_ac_eff_ohm = P_ac_W over the AC
    current squared; and for the set ac_resolved (the smallest share among
    the windings that carry AC), P_ac_rest_W, net_dc_At and net_ac_rms_At,
    the DC and the AC RMS of the net ampere-turns within those harmonics.
    """
    if not np.isfinite(f0_hz) or f0_hz <= 0:
        raise ValueError("fundamental frequency must be finite and positive")
    unknown = set(waveforms) - {w.name for w in plan.windings}
    if unknown:
        raise ValueError("Waveforms supplied for unknown winding(s): " + ", ".join(sorted(unknown)))
    if core is None:
        core = CoreDims()
    if harmonics is None:
        harmonics = int(min(200, max(10, WAVEFORM_F_MAX_HZ // f0_hz)))
    if not isinstance(harmonics, (int, np.integer)) or harmonics < 1:
        raise ValueError("harmonics must be a positive whole number")
    if R_turn_dc is None:
        R_turn_dc = turn_dcr_fdm(d, stack.cu_weight, temp_C, grid_mm)
    dc = winding_dcr(d, plan, stack, temp_C, grid_mm, R_turn=R_turn_dc)
    returned, above = _mmf_return_shares(mmf_return, stack, core, gap_mm, t_adh_um,
                                         mat, pcb_bottom_clearance_mm)
    segments = {w.name: tuple(waveforms.get(w.name, ())) for w in plan.windings}
    spectra = {name: waveform_spectrum(wave, harmonics) for name, wave in segments.items()}
    t = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0
    eta = ((d.r_out_win - d.r_in_win)
           / ((core.dout_nom - core.din_nom) / 2)) if porosity else 1.0
    ac = {w.name: 0.0 for w in plan.windings}
    by_harmonic = []
    net_ac_sq = 0.0
    top = max(3, harmonics // 10)              # the harmonics that stand for what lies above
    top_sq = top_skin = top_proximity = 0.0
    for k in range(1, harmonics + 1):
        cur = {n: np.sqrt(2.0) * sp["c"][k - 1] for n, sp in spectra.items()}
        phi = (t / skin_depth_mm(k * f0_hz, temp_C)) * np.sqrt(eta)
        skin, proximity = _dowell_coefficients(phi)
        loss = _harmonic_layer_loss(plan, stack, cur, above, R_turn_dc, skin, proximity)
        total = 0.0
        for w in plan.windings:
            part = loss[w.name] + abs(cur[w.name]) ** 2 * dc["windings"][w.name]["R_link_vias"]
            ac[w.name] += part
            total += part
        if k > harmonics - top:
            weight = sum(abs(i)**2 for i in cur.values())
            top_sq += weight
            top_skin += weight * skin
            top_proximity += weight * proximity
        by_harmonic.append(total)
        net_ac_sq += abs(sum(w.turns * cur[w.name] for w in plan.windings)) ** 2
    out = {"harmonics": int(harmonics), "f_top_hz": harmonics * f0_hz, "f0_hz": f0_hz,
           "windings": {}, "P_ac_by_harmonic_W": by_harmonic, "mmf_return": returned,
           "net_dc_At": float(sum(w.turns * spectra[w.name]["mean"] for w in plan.windings)),
           "net_ac_rms_At": float(np.sqrt(net_ac_sq))}
    tail = _waveform_tail_loss(plan, stack, segments, spectra, above, R_turn_dc,
                               top_skin / top_sq if top_sq else skin,
                               top_proximity / top_sq if top_sq else proximity)
    shares, rest_total = [], 0.0
    for w in plan.windings:
        sp = spectra[w.name]
        ac_sq = max(sp["rms"] ** 2 - sp["mean"] ** 2, 0.0)
        got = float(2.0 * np.sum(np.abs(sp["c"]) ** 2))
        row = dc["windings"][w.name]
        R_dc = row["R_total"]
        P_dc = sp["mean"] ** 2 * R_dc
        # the current above the sum: skin effect alone at the top frequency is the least it meets
        rest_sq = max(ac_sq - got, 0.0) if ac_sq > 1e-30 else 0.0
        R_top = (R_dc - row["R_link_vias"]) * skin + row["R_link_vias"]
        P_rest = max(rest_sq * R_top, tail[w.name] + rest_sq * row["R_link_vias"])
        if rest_sq > 0:
            R_top = P_rest / rest_sq
        P_ac = ac[w.name] + P_rest
        rest_total += P_rest
        resolved = min(1.0, got / ac_sq) if ac_sq > 1e-30 else 1.0
        if ac_sq > 1e-30:
            shares.append(resolved)
        out["windings"][w.name] = {
            "I_rms": sp["rms"], "I_dc": sp["mean"], "I_ac_rms": float(np.sqrt(ac_sq)),
            "R_dc_ohm": R_dc, "P_dc_W": float(P_dc), "P_ac_W": float(P_ac),
            "P_ac_rest_W": float(P_rest), "R_top_ohm": float(R_top),
            "P_W": float(P_dc + P_ac),
            "R_ac_eff_ohm": (float(P_ac / ac_sq) if ac_sq > 1e-30 else None),
            "ac_resolved": resolved}
    out["ac_resolved"] = min(shares) if shares else 1.0
    out["P_ac_rest_W"] = float(rest_total)
    return out


def ideal_winding_waveforms(plan: WindingPlan, shape: str, duty: float,
                            I_rms: dict, ripple_A: float = 0.0) -> dict:
    """The textbook current waveform of each winding, scaled to its RMS.

    duty is the on-time over the period. ripple_A is the current change of
    the driven winding over the on-pulse (volt-seconds over inductance);
    the driven winding is the first primary. Signs are MMF signs.

      "pulse"    every winding carries a flat pulse during the on-time,
                 secondaries against primaries: a forward-type transformer.
                 The magnetizing ramp is left out.
      "flyback"  the driven winding ramps during the on-time. Every other
                 winding carries the core's ampere-turns on from the moment
                 it switches off, in the same sense: down to zero
                 (discontinuous) when the driven current starts each pulse
                 from zero, down to the valley (continuous) otherwise.
      "ripple"   DC with a triangular ripple of ripple_A, or a triangular
                 pulse when the RMS is too small for the current to stay
                 above zero: an inductor.

    Returns {"segments": {winding: [...]}, "text", "notes", "mode",
    "mismatch"}. Each waveform has exactly the RMS entered for its winding.

    v7.10.1: "mismatch" lists what the RMS currents entered cannot do with
    these volt-seconds, as sentences (empty when they agree):
      - the driven winding's RMS is below that of the ramp the volt-seconds
        impose on it, started from zero: ripple_A * sqrt(duty / 3). An
        energized inductor entered at 0 A is the plainest case.
      - in a flyback the other windings do not pick up, within 10 %, the
        ampere-turns the driven winding holds when it switches off.
    The waveforms are still built to the RMS entered; the caller decides
    what a mismatch means (operating_point() sets currents_ok False and no
    pass is shown). "mismatch_short" holds the same findings as one-line
    cautions for a chart.
    """
    if shape not in ("pulse", "flyback", "ripple"):
        raise ValueError("unknown waveform shape '%s'" % shape)
    if not np.isfinite(duty) or not 0.0 < duty < 1.0:
        raise ValueError("duty must lie between 0 and 1")
    if not np.isfinite(ripple_A) or ripple_A < 0:
        raise ValueError("ripple current must be finite and nonnegative")
    rms = {w.name: float(I_rms.get(w.name, 0.0)) for w in plan.windings}
    if any(not np.isfinite(v) or v < 0 for v in rms.values()):
        raise ValueError("RMS currents must be finite and nonnegative")
    driven = next(w for w in plan.windings if w.role == "primary")
    D, notes, seg, mismatch, short = float(duty), [], {}, [], []
    if shape == "pulse":
        for w in plan.windings:
            peak = rms[w.name] / np.sqrt(D) * (1.0 if w.role == "primary" else -1.0)
            seg[w.name] = [(0.0, D, peak, peak)] if peak else []
        return {"segments": seg, "mode": "pulse", "notes": notes, "mismatch": mismatch,
                "mismatch_short": short,
                "text": "flat pulses during the on-time, secondaries against primaries"}

    # the least RMS that carries the ramp of the volt-seconds: from zero, over the on-time
    least = ripple_A * np.sqrt(D / 3.0)
    if ripple_A > 0 and rms[driven.name] < least * (1.0 - 0.005):
        mismatch.append(
            ("%s carries no current, but" % driven.name if rms[driven.name] <= 0 else
             "%s at %.3f A RMS cannot carry the ramp:" % (driven.name, rms[driven.name]))
            + " the volt-seconds entered ramp it by %.3f A, which is %.3f A RMS even from zero."
            % (ripple_A, least)
            + ("" if rms[driven.name] <= 0 else " Its waveform is scaled to the RMS entered."))
        short.append(
            ("%s carries no current, but the volt-seconds ramp it by %.3f A (%.3f A RMS from zero)"
             % (driven.name, ripple_A, least)) if rms[driven.name] <= 0 else
            ("%s at %.3f A RMS is below the %.3f A RMS that the volt-second ramp of %.3f A "
             "carries from zero" % (driven.name, rms[driven.name], least, ripple_A)))

    def unit_ramp():
        """The driven winding's on-time ramp: (valley, peak) and the mode."""
        I = rms[driven.name]
        if I <= 0:
            return 0.0, 0.0, "off"
        if ripple_A <= 0:
            flat = I / np.sqrt(D)
            return flat, flat, "continuous"
        x = 4.0 * I * I / D - ripple_A ** 2 / 3.0
        if x >= ripple_A ** 2 * (1.0 + 1e-9):
            valley = (np.sqrt(x) - ripple_A) / 2.0
            if valley > 0.005 * ripple_A:
                return valley, valley + ripple_A, "continuous"
        # starts from zero; below the ramp of the volt-seconds it is scaled to the RMS
        # entered, and "mismatch" says so (a note here until v7.10.0)
        peak = I * np.sqrt(3.0 / D)
        return 0.0, peak, "discontinuous"

    if shape == "ripple":
        I = rms[driven.name]
        if I > 0 and ripple_A > 0 and I >= ripple_A / np.sqrt(3.0):
            mean = np.sqrt(max(I * I - ripple_A ** 2 / 12.0, 0.0))
            lo, hi = mean - ripple_A / 2.0, mean + ripple_A / 2.0
            base, mode = [(0.0, D, lo, hi), (D, 1.0, hi, lo)], "continuous"
            text = "DC with a %.3f A peak-to-peak triangular ripple" % ripple_A
        elif I > 0 and ripple_A > 0:
            span = 3.0 * I * I / ripple_A ** 2      # conducting share of the period
            if span >= D:
                base = [(0.0, D, 0.0, ripple_A), (D, span, ripple_A, 0.0)]
            else:
                peak = I * np.sqrt(3.0 / D)         # scaled to the RMS entered: see "mismatch"
                base = [(0.0, D, 0.0, peak)]
            mode, text = "discontinuous", "triangular pulses that return to zero"
        else:
            base, mode, text = ([(0.0, 1.0, I, I)] if I else []), "dc", "DC only"
        for w in plan.windings:
            scale = (rms[w.name] / I) if I else 0.0
            if I == 0 and rms[w.name]:
                seg[w.name] = [(0.0, 1.0, rms[w.name], rms[w.name])]
            else:
                seg[w.name] = [(a, b, y0 * scale, y1 * scale) for a, b, y0, y1 in base]
        return {"segments": seg, "mode": mode, "notes": notes, "text": text,
                "mismatch": mismatch, "mismatch_short": short}

    # flyback
    valley, peak, mode = unit_ramp()
    seg[driven.name] = [(0.0, D, valley, peak)] if peak else []
    others = [w for w in plan.windings if w.name != driven.name]
    carried = sum(w.turns * rms[w.name] for w in others)
    if mode == "continuous":
        r = valley / peak if peak else 0.0
        form = np.sqrt((1.0 - D) * (1.0 + r + r * r) / 3.0)
        for w in others:
            top = rms[w.name] / form
            seg[w.name] = [(D, 1.0, top, top * r)] if top else []
        text = "continuous flyback: %s during the on-time, the others after it" % driven.name
    else:
        span = 0.0
        if carried > 0 and peak > 0:
            span = 3.0 * carried ** 2 / (driven.turns * peak) ** 2
            # At boundary conduction the squared RMS reconstruction may
            # overshoot the off-time by a few ulps. Clamp without falsely
            # invalidating the inferred reset in the core-loss calculation.
            if span > 1.0 - D + 1e-14:
                notes.append("The other windings' RMS currents are too large to fall to zero "
                             "before the next pulse; they are spread over the whole off-time.")
            span = min(span, 1.0 - D)
        elif carried > 0:
            span = 1.0 - D
        for w in others:
            top = rms[w.name] * np.sqrt(3.0 / span) if span > 0 else 0.0
            seg[w.name] = [(D, D + span, top, 0.0)] if top else []
        text = ("discontinuous flyback: %s ramps from zero, the others fall to zero "
                "over %.0f %% of the period" % (driven.name, 100 * span) if peak else
                "the windings after the on-time only")
    # ampere-turns are continuous through the switch-off: what the driven winding holds,
    # the others pick up
    held = driven.turns * peak
    taken = sum(w.turns * seg[w.name][0][2] for w in others if seg[w.name])
    if held > 0 and abs(taken - held) > 0.10 * held:
        text_ = ("At switch-off %s holds %.3f A·turn and the other windings pick up %.3f "
                 "(%.0f %%). Ampere-turns are continuous in a flyback."
                 % (driven.name, held, taken, 100.0 * taken / held))
        brief = ("at switch-off %s holds %.3f A·turn and the other windings pick up %.3f"
                 % (driven.name, held, taken))
        if mode == "continuous" and len(others) == 1:
            fits = held / others[0].turns * form
            text_ += " %s would carry %.3f A RMS." % (others[0].name, fits)
            brief += "; %s would carry %.3f A RMS" % (others[0].name, fits)
        mismatch.append(text_)
        short.append(brief)
    return {"segments": seg, "mode": mode, "notes": notes, "text": text, "mismatch": mismatch,
            "mismatch_short": short}


# ---- v7.10.0: the copper RESISTANCE MATRIX -------------------------------------------
# At one frequency the layer model is a quadratic form in the winding currents,
#     P_cu = I^H R(f) I,
# so one matrix holds every drive: balanced, one winding open, any split between
# two secondaries, any phase. No excitation is solved for it. The heat that lands
# in ONE winding's copper is a quadratic form of its own (regions_ohm), and that
# is what an effective resistance needs: the port matrix says how much heat a
# drive makes, not where it is deposited.

AC_MATRIX_CONVENTION = "Positive current enters each winding at IN and exits at OUT."
AC_MATRIX_DIAGONAL = "A diagonal cell is that winding driven alone, every other winding open."


def _validate_mmf_shares(above, stack):
    if len(above) != len(stack.layer_windings):
        raise ValueError("above needs one share per stack layer")
    if any(not np.isfinite(a) or not 0 <= a <= 1 for a in above):
        raise ValueError("Each MMF return share must be finite and between 0 and 1.")


def _mmf_return_shares(mmf_return, stack: Stackup, core: CoreDims, gap_mm, t_adh_um,
                       mat, pcb_bottom_clearance_mm, mating: str = "catalog") -> tuple:
    """(mmf_return_above() result or None, one share per layer or None) for
    an mmf_return argument: "core", "face" or the shares themselves."""
    if isinstance(mmf_return, str):
        if mmf_return not in ("core", "face"):
            raise ValueError("mmf_return must be 'core', 'face' or one share per layer")
        if mmf_return == "face":
            return None, None
        returned = mmf_return_above(stack, core, gap_mm or 0.0, t_adh_um, mat,
                                    pcb_bottom_clearance_mm, mating=mating)
        return returned, returned["above"]
    above = [float(x) for x in mmf_return]
    _validate_mmf_shares(above, stack)
    return None, above


def field_model_warning(solver, t_adh_um, terminal_feed="ideal"):
    """Known limits at the selected port plane, even on a passive matrix.

    A center-post cut alone does not introduce the outer-leg bondline.
    A top feed changes how the plated terminal currents close.
    """
    if solver == "coupled" and t_adh_um > 0:
        return ("Bonded Coupled foil can overpredict resistance with net ampere-turns. "
                "Check single drives and mesh sensitivity before using this matrix.")
    if solver == "plated" and terminal_feed == "ideal":
        return ("Plated device terminals can overpredict end-foil loss. "
                "Compare only with matching terminal contacts.")
    return ""


def ac_resistance_matrix(d: Derived, plan: WindingPlan, stack: Stackup, f_hz: float,
                         temp_C: float = 20.0, core: CoreDims = None,
                         porosity: bool = True, R_turn_dc: float = None,
                         grid_mm: float = 0.05, gap_mm: float = None,
                         t_adh_um: float = 0.0, mat: dict = None,
                         pcb_bottom_clearance_mm: float = None,
                         mmf_return="core", mating: str = "catalog", *,
                         solver=None, mesh="standard", terminal_feed="ideal",
                         include_top_feed=False) -> dict:
    """Winding-port copper resistance in ohms, for RMS currents entering IN.

    The default 2D solver resolves foil-width and thickness currents and connects
    the actual series turns and parallel layers. Its nominal core faces, gap and
    adhesive follow the exported geometry. 'mating' selects the approximation
    only in the 1D solver. Use matrix_copper_loss to apply either result to
    complex currents, including dissipated power in an open winding.

    solver='coupled' solves planar currents and their through-thickness
    profiles together. solver='plated' adds finite rim transfer and cylindrical
    wall currents for drilled vias. solver='rings' provides closed annuli with ideal
    connections for field benchmarks. These three solvers use a 3D magnetic
    return for matching ferrite halves, including the center gap and adhesive
    joint. Asymmetric assemblies such as an ER half with an I plate use an
    axisymmetric return.
    solver='horseshoe' adds finite in-plane sheets and individual contact rims.
    It computes the DC reference from the same sheet mesh. Its non-overlapping
    opposite/facing/tips matrices partition each sheet's copper heat. Mirror
    probes are overlapping samples in winding-local coordinates.
    solver='layers' uses frequency-dependent foil impedance and solves parallel
    current sharing in a one-dimensional window. solver='1d' selects the legacy
    equal-sharing Dowell layers. For existing callers an explicit face
    return, per-layer MMF shares or disabled porosity also selects 1D when
    solver is omitted. mesh selects the resolution of the 2D field calculation.
    With a coupled solver, terminal_feed='maxwell_top' feeds the PCB vias
    from the top face. Alternatively include_top_feed=True attaches that board
    model as maxwell_top_board to the ideal-terminal result, sharing the foil
    field solve. Both board matrices exclude the above-board fixture.
    With solver='plated', the top-fed report also holds maxwell_boundary,
    a separate solve with straight pins and PCB currents coupled. Its
    board entry isolates PCB heat with those same pins attached. Check the
    returned model_warning for known limits specific to that terminal plane.
    """
    legacy_options = not porosity or not (isinstance(mmf_return, str) and mmf_return == "core")
    if solver is None:
        solver = "1d" if legacy_options else "2d"
    if terminal_feed not in ("ideal", "maxwell_top"):
        raise ValueError("terminal_feed must be 'ideal' or 'maxwell_top'")
    if include_top_feed and terminal_feed != "ideal":
        raise ValueError("include_top_feed requires ideal terminals on the base matrix")
    if solver in ("2d", "layers", "horseshoe", "coupled", "plated", "rings"):
        if legacy_options:
            raise ValueError("MMF shares and porosity overrides require solver='1d'")
        from planar_magnetics_field_network import solve_winding_matrix
        return solve_winding_matrix(
            d, plan, stack, f_hz, temp_C, core=core or CoreDims(), mat=mat,
            gap_mm=gap_mm or 0.0, t_adh_um=t_adh_um,
            pcb_bottom_clearance_mm=pcb_bottom_clearance_mm, R_turn_dc=R_turn_dc,
            grid_mm=grid_mm, mesh=mesh, mating=mating, solver=solver,
            terminal_feed=terminal_feed, include_top_feed=include_top_feed)
    if solver != "1d":
        raise ValueError("solver must be '1d', 'layers', '2d', 'rings', 'coupled', 'plated' or 'horseshoe'")
    if terminal_feed != "ideal" or include_top_feed:
        raise ValueError("Top-fed terminals require the 2D field or coupled foil solver")
    return _ac_resistance_matrix_1d(
        d, plan, stack, f_hz, temp_C, core, porosity, R_turn_dc, grid_mm, gap_mm,
        t_adh_um, mat, pcb_bottom_clearance_mm, mmf_return, mating)


def _ac_resistance_matrix_1d(d, plan, stack, f_hz, temp_C, core, porosity, R_turn_dc,
                             grid_mm, gap_mm, t_adh_um, mat, pcb_bottom_clearance_mm,
                             mmf_return, mating):
    """Copper resistance matrix R(f) of the windings, N x N, one winding or more.

    For RMS winding currents I (signed, or complex phasors) at f_hz the
    copper loss of the 1-D layer model is exactly

        P_cu = I^H R I = sum_i R_ii |I_i|^2 + 2 sum_{i<j} R_ij Re(I_i* I_j)

    R is real, symmetric and positive semidefinite. R_ii is winding i driven
    alone with every other winding open: no ampere-turn cancellation, and
    the eddy loss its field induces in the open windings' copper is part of
    it. R_ij says how the fields of two windings add in the total. Positive
    current enters a winding at IN, so two windings that oppose each other
    through the window have currents of opposite sign and positive R_ij
    lowers their joint loss.

    The same layer formula as ac_resistance(), written in the winding
    currents: a layer of winding w carries a = I_w / parallel and sits
    between the MMFs F0 and Fh, each a linear form in the currents, and
    loses R_turn_dc * (skin * a^2 + proximity * (F0 + Fh)^2). Link vias
    enter their own winding's diagonal at the DC value.

    mmf_return is ac_resistance()'s. Every entry on its own is a drive with
    a NET MMF, so the entries depend on where the core takes it: "core"
    (default) through the gap, the joint and the ferrite as
    mmf_return_above() places them (gap_mm, t_adh_um, mat, the board
    position, mating), "face" counted from zero at the top face as
    ac_open_r_matrix() did up to v7.9.1, or one share per layer. The two
    rules differ by terms that contain the turns vector N, so c^T R c is
    the same under both for every current set with c . N = 0: a balanced
    drive does not depend on the rule, its split into entries does.

    regions_ohm[w] is the matrix of the heat in winding w's own sheets and
    link vias; they add up to R. matrix_copper_loss() applies both to a
    drive. One-dimensional like ac_resistance(): gap-fringe loss, slit and
    tab crowding, and unequal sharing between paralleled sheets are outside
    it, and an open-winding entry has more of its loss outside the model
    than a balanced drive has.

    Returns {"names", "R_ohm", "regions_ohm", "R_dc_ohm", "Fr_alone" (R_ii
    over the winding's DC resistance), "turns", "f_hz", "temp_C",
    "delta_mm", "phi", "eta", "R_turn_dc", "rule", "mmf_return", "model"
    (one line on what the numbers are, also in "model_parts"), "note"}.
    """
    if core is None:
        core = CoreDims()
    t = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0
    delta = skin_depth_mm(f_hz, temp_C)
    eta = ((d.r_out_win - d.r_in_win)
           / ((core.dout_nom - core.din_nom) / 2)) if porosity else 1.0
    phi = (t / delta) * np.sqrt(eta)
    skin, proximity = _dowell_coefficients(phi)
    if R_turn_dc is None:
        R_turn_dc = turn_dcr_fdm(d, stack.cu_weight, temp_C, grid_mm)
    dc = winding_dcr(d, plan, stack, temp_C, grid_mm, R_turn=R_turn_dc)
    returned, above = _mmf_return_shares(mmf_return, stack, core, gap_mm, t_adh_um, mat,
                                         pcb_bottom_clearance_mm, mating)
    names = [w.name for w in plan.windings]
    n = len(names)
    index = {name: i for i, name in enumerate(names)}
    par = {w.name: w.parallel for w in plan.windings}
    steps = []                               # one current step per copper layer, in the winding currents
    for name in stack.layer_windings:
        a = np.zeros(n)
        if name != BLANK_LAYER:
            a[index[name]] = 1.0 / par[name]
        steps.append(a)
    net = np.sum(steps, axis=0) if steps else np.zeros(n)      # the turns of each winding
    regions = {name: np.zeros((n, n)) for name in names}
    F = np.zeros(n)
    for k, (name, a) in enumerate(zip(stack.layer_windings, steps)):
        if name == BLANK_LAYER:              # a blank moves no MMF and holds no copper
            continue
        F0, F = F, F + a
        b = F0 + F
        if above is not None:
            b = b - 2.0 * above[k] * net
        regions[name] += R_turn_dc * (skin * np.outer(a, a) + proximity * np.outer(b, b))
    for name in names:
        regions[name][index[name], index[name]] += dc["windings"][name]["R_link_vias"]
    R = np.zeros((n, n))
    for name in names:
        R += regions[name]
    rule = mmf_return if isinstance(mmf_return, str) else "shares"
    parts = {"kind": "1-D estimate",
             "net_mmf": {"core": "returned through the core", "face": "counted from the top face",
                         "shares": "returned by the shares given"}[rule],
             "gap_fringing": "excluded"}
    return {"solver": "1d", "names": tuple(names), "R_ohm": R.tolist(),
            "regions_ohm": {name: regions[name].tolist() for name in names},
            "R_dc_ohm": {name: dc["windings"][name]["R_total"] for name in names},
            "Fr_alone": {name: float(R[i, i] / dc["windings"][name]["R_total"])
                         for i, name in enumerate(names)},
            "turns": {w.name: w.turns for w in plan.windings},
            "f_hz": f_hz, "temp_C": temp_C, "delta_mm": delta, "phi": phi, "eta": eta,
            "R_turn_dc": R_turn_dc, "rule": rule, "mmf_return": returned,
            "model": "%(kind)s  ·  net MMF %(net_mmf)s  ·  gap fringing %(gap_fringing)s" % parts,
            "model_parts": parts,
            "note": "diagonals are the OTHER-NETS-OPEN condition"}


def matrix_copper_loss(matrix: dict, currents: dict) -> dict:
    """Copper loss of one drive from ac_resistance_matrix().

    currents maps every winding to its RMS current in amperes: signed, or
    a complex phasor when the windings are not simply in phase or opposed.
    Positive enters at IN. Returns the total P_W = I^H R I, the net
    ampere-turns net_At, and per winding the current I_A, the heat in its
    own copper P_W (from its region matrix), R_dc_ohm, and R_eff_ohm = P_W
    / |I|^2 with Fr_eff = R_eff / R_dc. A winding with no current can
    still heat: its P_W is the eddy loss the others induce in it, and its
    effective resistance is None, not zero. "terms" lists what adds up to
    P_W: (windings, watts) with one winding for R_ii |I_i|^2 and two for
    2 Re(R_ij I_i* I_j). A term describes the total power decomposition.
    The regional matrices locate the heat.

    Where resolved, P_z_W is the part of P_W dissipated by current normal
    to the foil plane. It excludes the via barrels and external leads.
    Enabling these paths can also change the in-plane current distribution.
    """
    names = matrix["names"]
    if set(currents) != set(names):
        raise ValueError("provide one current for every winding: " + ", ".join(names))
    I = np.array([complex(currents[name]) for name in names])
    if not (np.isfinite(I.real).all() and np.isfinite(I.imag).all()):
        raise ValueError("provide one finite current for every winding")
    real = bool(np.all(I.imag == 0))
    R = np.asarray(matrix["R_ohm"], dtype=float)
    # A physical subset of the total heat (e.g. PCB within the coupled
    # boundary solve) can have a nonzero imaginary skew part.
    if not real and "R_imag_ohm" in matrix:
        R = R + 1j*np.asarray(matrix["R_imag_ohm"], dtype=float)
    out = {"P_W": float((I.conj() @ R @ I).real), "windings": {}}
    out["terms"] = ([((names[i],), float(R[i, i].real * abs(I[i]) ** 2)) for i in range(len(names))]
                    + [((names[i], names[j]), float(2.0 * (R[i, j] * I[i].conjugate() * I[j]).real))
                       for i in range(len(names)) for j in range(i + 1, len(names))])
    net = complex(sum(matrix["turns"][name] * value for name, value in zip(names, I)))
    out["net_At"] = float(net.real) if real else abs(net)
    for name, value in zip(names, I):
        region = np.asarray(matrix["regions_ohm"][name], dtype=float)
        if "regions_imag_ohm" in matrix and not real:
            region = region + 1j * np.asarray(matrix["regions_imag_ohm"][name])
        heat = float((I.conj() @ region @ I).real)
        square = float(abs(value) ** 2)
        R_dc = matrix["R_dc_ohm"][name]
        R_eff = heat / square if square > 0 else None
        out["windings"][name] = {
            "I_A": float(value.real) if real else complex(value), "P_W": heat,
            "R_dc_ohm": R_dc, "R_eff_ohm": R_eff,
            "Fr_eff": None if R_eff is None else R_eff / R_dc}
    if "transverse_ohm" in matrix:
        # The Jz subtotal is already in the regional and terminal matrices.
        # An open winding can dissipate it via induced loops.
        z_watts = _region_quadratics(I, matrix["transverse_ohm"], matrix["transverse_imag_ohm"])
        out["P_z_W"] = float(z_watts.sum())
        for winding in out["windings"].values():
            winding["P_z_W"] = 0.0
        for name, power in zip(matrix["transverse_owners"], z_watts):
            out["windings"][name]["P_z_W"] += float(power)
    return out


def shorted_winding_impedance(matrix: dict, driven: str, shorted: str) -> dict:
    """Input impedance at one port with an ideal short on another, all others open.

    Use matrices from the same solution and terminal convention. The current
    ratio is the complex shorted-port current per ampere entering the driven
    port. L_H is the apparent series inductance Im(Zin)/omega at this frequency.
    """
    names = tuple(matrix["names"])
    if driven == shorted or driven not in names or shorted not in names:
        raise ValueError("Select two distinct winding ports in the matrix")
    if "L_field_H" not in matrix:
        raise ValueError("Short-circuit analysis requires both resistance and inductance matrices")
    f = matrix["f_hz"]
    if not np.isfinite(f) or f <= 0:
        raise ValueError("Short-circuit analysis requires a positive, finite frequency")
    r = np.asarray(matrix["R_ohm"], dtype=float)
    l = np.asarray(matrix["L_field_H"], dtype=float)
    if (r.shape != (len(names), len(names)) or l.shape != r.shape or
            not np.isfinite(r).all() or not np.isfinite(l).all()):
        raise ValueError("Expected finite square port matrices in winding order")
    omega = 2 * np.pi * f
    z = r + 1j * omega * l
    p, s = names.index(driven), names.index(shorted)
    if z[s, s] == 0:
        raise ValueError("The shorted winding has zero self impedance")
    ratio = -z[s, p] / z[s, s]
    zin = z[p, p] + z[p, s] * ratio
    currents = dict.fromkeys(names, 0j)
    currents.update({driven: 1.0 + 0j, shorted: complex(ratio)})
    return {"Z_ohm": complex(zin), "R_ohm": float(zin.real),
            "L_H": float(zin.imag / omega), "current_ratio": complex(ratio),
            "currents": currents}


def _region_quadratics(current, real, imaginary):
    """Evaluate Hermitian region matrices using complex RMS port currents."""
    if not len(real):
        return np.empty(0)
    regions = np.asarray(real) + 1j * np.asarray(imaginary)
    return np.einsum("i,kij,j->k", current.conj(), regions, current).real


def _foil_profile(matrix, current):
    sheets = np.asarray(matrix["sheet_current_real"]) + 1j * np.asarray(matrix["sheet_current_imag"])
    watts = _region_quadratics(current, matrix["foil_regions_ohm"], matrix["foil_regions_imag_ohm"])
    foils = [{"layer": layer + 1, "I_A": complex(amps), "P_W": float(power)}
             for layer, amps, power in zip(matrix["active_layer_indices"], sheets @ current, watts)]
    if "transverse_ohm" in matrix:
        z_watts = _region_quadratics(current, matrix["transverse_ohm"], matrix["transverse_imag_ohm"])
        for foil, power in zip(foils, z_watts):
            foil["P_z_W"] = float(power)
    if "sheet_zones_ohm" in matrix:
        zone_watts = {name: _region_quadratics(current, real, matrix["sheet_zones_imag_ohm"][name])
                      for name, real in matrix["sheet_zones_ohm"].items()}
        for i, foil in enumerate(foils):
            foil["zone_loss_W"] = {name: float(values[i]) for name, values in zone_watts.items()}
    return foils


def stackup_field_profile(matrix: dict, currents: dict) -> dict:
    """Foil heat, series-link heat and cycle-averaged magnetic energy between foils.

    Layer numbers are one based, from the top of the PCB. A spacer extends between
    adjacent populated foils across their radial overlap, including intervening
    blank layers. These regional energies exclude the core, copper and outer air.
    Finite sheet results include zone_loss_W on each foil. Its opposite, facing
    and tips terms sum to that foil's P_W and exclude barrel and fixture losses.
    The optional P_z_W reports the through-thickness share of that same heat.
    """
    if "spacer_L_H" not in matrix:
        raise ValueError("Stackup energy requires a coupled foil or 2D field solution")
    loss = matrix_copper_loss(matrix, currents)
    current = np.array([complex(currents[name]) for name in matrix["names"]])
    energy = 0.5 * _region_quadratics(current, matrix["spacer_L_H"], matrix["spacer_L_imag_H"])
    spacers = [{"top_layer": top + 1, "bottom_layer": bottom + 1,
                "thickness_mm": float(thickness), "energy_J": float(value)}
               for (top, bottom), thickness, value in
               zip(matrix["spacer_layer_pairs"], matrix["spacer_thickness_mm"], energy)]
    def via_heat(prefix):
        result = {}
        for name in matrix["names"]:
            region = (np.asarray(matrix[prefix + "_ohm"][name])
                      + 1j * np.asarray(matrix[prefix + "_imag_ohm"][name]))
            result[name] = float((current.conj() @ region @ current).real)
        return result

    link_heat = via_heat("via_regions")
    if "terminal_via_regions_ohm" in matrix:
        series_link_heat = via_heat("link_via_regions")
        terminal_heat = via_heat("terminal_via_regions")
    else:
        # Earlier device-port matrices modelled only the inter-turn links.
        series_link_heat = link_heat.copy()
        terminal_heat = dict.fromkeys(matrix["names"], 0.0)
    result = {"foils": _foil_profile(matrix, current), "spacers": spacers,
              "series_link_loss_W": series_link_heat, "terminal_feed_loss_W": terminal_heat,
              "link_loss_W": link_heat, "P_W": loss["P_W"], "spacer_energy_J": float(energy.sum())}
    if "P_z_W" in loss:
        result["P_z_W"] = loss["P_z_W"]
    return result


def acr_drive(plan: WindingPlan, winding_currents: dict = None) -> dict:
    """The set of winding currents an AC-resistance result is reported for.

    None is the normalized set of default_winding_currents(): 1 A in every
    primary and the secondaries sharing the ampere-turns that balance them,
    or 1 A in the only winding of an inductor (a reference excitation: a
    single winding has nothing to balance it). Otherwise one finite signed
    RMS current per winding, not all zero; zero leaves a winding open.
    Returns {"currents", "kind": "balanced" | "reference" | "entered",
    "label", "net_At" (zero when the set balances within a part per
    million), "open": [windings with no current]}.
    """
    names = [w.name for w in plan.windings]
    if winding_currents is None:
        currents = default_winding_currents(plan)
        single = len(names) == 1
        kind = "reference" if single else "balanced"
        label = "1 A reference excitation" if single else "Normalized balanced drive"
    else:
        if set(winding_currents) != set(names):
            raise ValueError("provide one current for every winding: " + ", ".join(names))
        currents = {}
        for name in names:
            value = winding_currents[name]
            if isinstance(value, complex) or not np.isfinite(value):
                raise ValueError("provide one finite signed current for every winding")
            currents[name] = float(value)
        if not any(currents.values()):
            raise ValueError("at least one winding needs a current")
        kind, label = "entered", "Entered drive"
    net = float(sum(w.turns * currents[w.name] for w in plan.windings))
    carried = sum(w.turns * abs(currents[w.name]) for w in plan.windings)
    # Reported as balanced within a part per million: a ratio such as 7:3 typed
    # to six figures is a balanced drive. The loss itself uses the currents as given.
    if abs(net) <= 1e-6 * carried:
        net = 0.0
    return {"currents": currents, "kind": kind, "label": label, "net_At": net,
            "open": [name for name in names if currents[name] == 0]}


def ac_resistance_report(res: dict) -> str:
    """The drive, the heat in each winding and the copper resistance matrix
    of render_acr_fig() as plain text, with more digits than the charts."""
    drive, matrix = res["drive"], res["matrix"]
    names = matrix["names"]
    khz = "%g kHz" % (res["f_hz"] / 1e3)
    net = drive["net_At"]
    L = ["%s: one sine at %s, copper at %g °C. Signed RMS current enters IN."
         % (drive["label"], khz, res["temp_C"]),
         "  %-8s %11s %11s %13s %11s %13s" % ("winding", "I (A)", "R dc (mΩ)", "Cu loss (mW)",
                                               "R eff (mΩ)", "R eff / R dc")]
    for name in names:
        w = res["windings"][name]
        open_ = w["R_ac"] is None
        L.append("  %-8s %11s %11.4f %13.4f %11s %13s" % (
            name, "0" if open_ else "%+.6f" % drive["currents"][name],
            w["R_dc"] * 1e3, w["P_cu_W"] * 1e3,
            "—" if open_ else "%.4f" % (w["R_ac"] * 1e3),
            "—" if open_ else "%.4f" % w["Fr_eff"]))
    L.append("  %-8s %11s %11s %13.4f" % ("total", "", "", drive["P_W"] * 1e3))
    if "P_z_W" in drive:
        L.append("Through-thickness foil current (Jz) accounts for %.6g µW of the copper loss."
                 % (drive["P_z_W"] * 1e6))
        L.append("  " + ", ".join("%s %.6g µW" % (name, res["windings"][name]["P_z_W"] * 1e6)
                                for name in names))
        L.append("This mesh-sensitive subtotal excludes changes to in-plane heating caused by these paths.")
    L.append("Net ampere-turns %s." % ("0" if abs(net) < 1e-12 else "%+.6g" % net))
    if matrix.get("model_warning"):
        L.insert(1, "Caution: " + matrix["model_warning"])
    if drive["open"]:
        L.append("%s open (0 A): its copper still heats from the field of the others, and it "
                 "has no effective resistance." % ", ".join(drive["open"]))
    L += ["", "Copper resistance matrix, mΩ, at %s and %g °C." % (khz, res["temp_C"]),
          AC_MATRIX_CONVENTION,
          "  %-6s" % "" + "".join("%14s" % name for name in names)]
    for name, row in zip(names, matrix["R_ohm"]):
        L.append("  %-6s" % name + "".join("%14.6f" % (round(value * 1e3, 6) + 0.0) for value in row))
    L += [AC_MATRIX_DIAGONAL, matrix["model"].replace("  ·  ", " · ") + ".",
          "This drive from the matrix, I'RI: %.4f mW." % (drive["P_matrix_W"] * 1e3)]
    back = matrix["mmf_return"]
    if back:
        L.append("Net ampere-turns return through the core: %.0f %% at the %s, the rest along "
                 "the ferrite. A balanced drive does not depend on this; each matrix entry does."
                 % (100 * back["joint_share"],
                    "mating plane" if back["joint_depth_mm"] > 0 else "plate joint"))
    return "\n".join(L)


def _winding_design(d, plan, stack, core, gap_mm, t_adh_um, mat, pcb_bottom_clearance_mm):
    """Snapshot the inputs that must stay fixed when only the drive changes.

    The public design objects contain mutable layer lists and material maps.
    Storing their references would also mutate the identity of a cached solve.
    """
    from copy import deepcopy
    return (astuple(d), astuple(plan), astuple(stack), astuple(core or CoreDims()),
            float(gap_mm or 0.), float(t_adh_um), deepcopy(mat), pcb_bottom_clearance_mm)


def acr_field_result(d, plan, stack, f_hz, temp_C=20.0, core=None, gap_mm=None,
                     t_adh_um=0.0, mat=None, pcb_bottom_clearance_mm=None,
                     winding_currents=None, *, matrix=None, grid_mm=0.05, mesh=None,
                     solver=None):
    """Apply a signed RMS drive to a coupled-foil winding matrix for this design.

    A caller changing only the drive can reuse a matrix with the same
    design, including gap, bondline, material, stack and PCB placement.
    Omit mesh to inherit a supplied solve's mesh or use Standard for a new one.
    The matrix itself selects the terminal feed and mating convention.
    Foil heating excludes the interconnects, which enter the winding totals.
    This calculation does not access Tk or Matplotlib.
    """
    if matrix is None:
        matrix = ac_resistance_matrix(
            d, plan, stack, f_hz, temp_C, core=core, gap_mm=gap_mm, t_adh_um=t_adh_um,
            mat=mat, pcb_bottom_clearance_mm=pcb_bottom_clearance_mm, grid_mm=grid_mm,
            solver=solver or "2d", mesh="standard" if mesh is None else mesh)
    elif matrix.get("_winding_design") != _winding_design(
            d, plan, stack, core, gap_mm, t_adh_um, mat, pcb_bottom_clearance_mm):
        raise ValueError("The solved winding matrix does not match this design. "
                         "Recompute after changing geometry, windings, stack, core, material, "
                         "gap, adhesive or PCB placement.")
    elif mesh is not None and matrix.get("mesh") not in (None, mesh):
        raise ValueError("The solved winding matrix uses a different field mesh.")
    names = matrix["names"]
    if (matrix.get("solver") not in ("2d", "layers", "horseshoe", "coupled", "plated", "rings") or solver not in (None, matrix["solver"])
            or matrix["f_hz"] != f_hz or matrix["temp_C"] != temp_C
            or tuple(names) != tuple(w.name for w in plan.windings)):
        raise ValueError("A field report requires the matching winding matrix, frequency and temperature")
    drive = acr_drive(plan, winding_currents)
    loss = matrix_copper_loss(matrix, drive["currents"])
    drive.update(P_W=loss["P_W"], P_matrix_W=loss["P_W"], terms=loss["terms"])
    if "P_z_W" in loss:
        drive["P_z_W"] = loss["P_z_W"]
    windings = {}
    for name, item in loss["windings"].items():
        windings[name] = {"R_dc": matrix["R_dc_ohm"][name], "R_ac": item["R_eff_ohm"],
                          "P_cu_W": item["P_W"], "Fr_eff": item["Fr_eff"]}
        if "P_z_W" in item:
            windings[name]["P_z_W"] = item["P_z_W"]
    currents = np.asarray([drive["currents"][name] for name in names])
    turn = stack.turns_map(plan)
    profile = [{"winding": w, "turn": None if w == BLANK_LAYER else turn[i],
                "I_real": 0.0, "I_imag": 0.0, "P_foil_W": 0.0}
               for i, w in enumerate(stack.layer_windings)]
    if "P_z_W" in loss:
        for row in profile:
            row["P_z_W"] = 0.0
    for foil in _foil_profile(matrix, currents):
        current = foil["I_A"]
        row = profile[foil["layer"] - 1]
        row.update(I_real=current.real, I_imag=current.imag, P_foil_W=foil["P_W"])
        if "P_z_W" in foil:
            row["P_z_W"] = foil["P_z_W"]
        if "zone_loss_W" in foil:
            row["zone_loss_W"] = foil["zone_loss_W"]
    result = {"solver": matrix["solver"], "f_hz": f_hz, "temp_C": temp_C, "drive": drive, "windings": windings,
              "matrix": matrix, "net_MMF": drive["net_At"], "gapped": bool(gap_mm or t_adh_um),
              "profile": profile, "delta_mm": matrix["delta_mm"], "mmf_return": None,
              "sweep": None}
    result["report"] = ac_resistance_report(result)
    return result


def render_acr_fig(fig, d: Derived, plan: WindingPlan, stack: Stackup,
                   f_hz: float, temp_C: float = 20.0,
                   core: CoreDims = None, gap_mm: float = None,
                   t_adh_um: float = 0.0, mat: dict = None,
                   pcb_bottom_clearance_mm: float = None,
                   winding_currents: dict = None, *, solver="2d") -> dict:
    """AC-resistance report. The default shows the 2D sheet currents and losses
    at the selected frequency. The following sweep and MMF apply to solver='1d'.

    Left: the MMF staircase through the stack with per-layer F_R annotated
    at f_hz. Right: R_AC/R_DC vs frequency per winding, with f_hz marked.
    Returns the ac_resistance dict at f_hz. v7.9.1: gap_mm, t_adh_um, mat
    and the board position place the core's share of a net MMF (a single
    winding has nothing else to balance it); "sweep_kw" in the result
    carries them for a caller that repeats the sweep.

    v7.10.0: winding_currents is the drive the result is for (acr_drive():
    None is the normalized balanced set, zero leaves a winding open). The
    result also carries "drive" (the currents, their label, net ampere-
    turns, the total P_W from the layers, P_matrix_W and its terms from
    the matrix),
    "matrix" (ac_resistance_matrix() for the same inputs: it does not
    depend on the drive), "sweep" (the curves drawn) and "report"
    (ac_resistance_report()).
    """
    if solver in ("2d", "layers", "horseshoe", "coupled", "plated", "rings"):
        from planar_magnetics_visuals import figure_acr
        res = acr_field_result(d, plan, stack, f_hz, temp_C, core, gap_mm, t_adh_um,
                               mat, pcb_bottom_clearance_mm, winding_currents, solver=solver)
        figure_acr(fig, res, None, plan, stack, winding_colors(plan), view="losses")
        return res
    if solver != "1d":
        raise ValueError("solver must be '1d', 'layers', '2d', 'rings', 'coupled', 'plated' or 'horseshoe'")
    R_turn_dc = turn_dcr_fdm(d, stack.cu_weight, temp_C)
    where = dict(gap_mm=gap_mm, t_adh_um=t_adh_um, mat=mat,
                 pcb_bottom_clearance_mm=pcb_bottom_clearance_mm)
    drive = acr_drive(plan, winding_currents)
    entered = drive["kind"] == "entered"
    res = ac_resistance(d, plan, stack, f_hz, temp_C, core=core,
                        R_turn_dc=R_turn_dc, winding_currents=drive["currents"], **where)
    res["sweep_kw"] = where
    res["net_MMF"] = drive["net_At"]
    res["gapped"] = bool(gap_mm or t_adh_um)
    res["temp_C"] = temp_C
    res["matrix"] = ac_resistance_matrix(d, plan, stack, f_hz, temp_C, core=core,
                                         R_turn_dc=R_turn_dc, solver="1d", **where)
    drive["P_W"] = float(sum(w["P_cu_W"] for w in res["windings"].values()))
    by_matrix = matrix_copper_loss(res["matrix"], drive["currents"])
    drive["P_matrix_W"], drive["terms"] = by_matrix["P_W"], by_matrix["terms"]
    res["drive"] = drive
    colors = winding_colors(plan)
    ax1, ax2 = fig.subplots(1, 2)

    prof = res["profile"]
    xs, Fs = [0], [prof[0]["F0"] if prof else 0.0]
    for i, pl in enumerate(prof):
        xs += [i + 0.5, i + 1]; Fs += [pl["Fh"], pl["Fh"]]
    ax1.step(xs, Fs, where="post", color="#444444", lw=1.4)
    for i, pl in enumerate(prof):
        if pl["winding"] == BLANK_LAYER:       # v7.0: blank = flat step
            ax1.axvspan(i, i + 1, color="#d9d9d9", alpha=0.35, lw=0)
            ax1.text(i + 0.5, pl["Fh"] + 0.06, "L%d\n(blank)" % (i + 1),
                     ha="center", fontsize=7, color="#888888")
            continue
        if not pl["I"]:                        # v7.10.0: an open winding's layer
            ax1.text(i + 0.5, max(pl["F0"], pl["Fh"]) + 0.06, "L%d\n(open)" % (i + 1),
                     ha="center", fontsize=7, color=colors[pl["winding"]])
            continue
        ax1.bar(i + 0.5, pl["I"], bottom=pl["F0"], width=0.55,
                color=colors[pl["winding"]], alpha=0.55)
        ax1.text(i + 0.5, max(pl["F0"], pl["Fh"]) + 0.06,
                 "L%d\nm=%.2f\nFr=%.3f" % (i + 1, pl["m"], pl["Fr"]),
                 ha="center", fontsize=7)
    ax1.axhline(0, color="k", lw=0.6)
    ax1.set_xlabel("layer")
    ax1.set_ylabel("MMF (A turns)" if entered else "MMF (units of I_pri)")
    ax1.set_title("MMF staircase + per-layer Dowell F_R at %.0f kHz\n"
                  "(phi = %.3f, delta = %.1f um, porosity eta = %.3f)"
                  % (f_hz / 1e3, res["phi"], res["delta_mm"] * 1e3,
                     res["eta"]), fontsize=9)
    ax1.grid(True, lw=0.3, alpha=0.4)

    freqs = np.logspace(4, 7, 120)
    sweep = [ac_resistance(d, plan, stack, f, temp_C, core=core, R_turn_dc=R_turn_dc,
                           winding_currents=drive["currents"], **where) for f in freqs]
    res["sweep"] = {"f_hz": freqs.tolist(), "Fr_eff": {}}
    for wd in plan.windings:
        if wd.name in drive["open"]:           # no current: no effective resistance to plot
            res["sweep"]["Fr_eff"][wd.name] = None
            continue
        Frs = [float(r["windings"][wd.name]["Fr_eff"]) for r in sweep]
        res["sweep"]["Fr_eff"][wd.name] = Frs
        ax2.semilogx(freqs, Frs, color=colors[wd.name], lw=1.6,
                     label="%s  (R_ac = %.3f mohm here)"
                     % (wd.name, res["windings"][wd.name]["R_ac"] * 1e3))
    ax2.axvline(f_hz, color="#888888", ls="--", lw=1)
    ax2.set_xlabel("frequency (Hz)"); ax2.set_ylabel("R_AC / R_DC")
    ax2.set_title("winding AC factor vs frequency", fontsize=10)
    ax2.grid(True, which="both", lw=0.3, alpha=0.4); ax2.legend(fontsize=8)
    title = "AC resistance and winding MMF at the selected frequency"
    if abs(res["net_MMF"]) > 1e-9:
        ret = res["mmf_return"]
        title += ("\nNet ampere-turns return through the core: %.0f %% at the %s, the rest "
                  "along the ferrite."
                  % (100 * ret["joint_share"],
                     "mating plane" if ret["joint_depth_mm"] > 0 else "plate joint"))
        if res["gapped"]:
            title += ("\nGapped core: the field the gap throws sideways through the copper "
                      "(gap-fringe loss) is outside this 1-D model. Expect a field solve higher.")
    fig.suptitle(title, fontsize=10)
    res["report"] = ac_resistance_report(res)
    return res


# ------------------------------------------------------------------------------
# 11. WINDING CAPACITANCES (inter/intra, exact overlap + energy method)
# ------------------------------------------------------------------------------

EPS0_PF_MM = 8.854e-3     # pF/mm

DIELECTRICS = {           # (er, tan_d) typical values at ~1 MHz
    "FR4":            (4.4, 0.020),
    "Polyimide":      (3.4, 0.002),
    "Rogers RO4350B": (3.66, 0.0037),
    "PTFE":           (2.1, 0.0002),
    "Custom":         None,
}


@lru_cache(maxsize=8)
def _coil_rasters(geometry, rots_deg, grid_mm):
    """The rasters of _coil_masks() for one geometry and set of rotations.
    Kept for the few most recent: the capacitance estimate walks the same
    stack several times (plates, far layers, core). Read-only arrays."""
    outline = build_outline(Derived(*geometry))
    rmax = np.max(np.hypot(outline[:, 0], outline[:, 1])) + 3 * grid_mm
    xs = np.arange(-rmax, rmax + grid_mm / 2, grid_mm)
    masks = {r: _polygon_grid_mask(_rot2d(outline, r), xs, xs) for r in rots_deg}
    for held in (*masks.values(), xs):
        held.flags.writeable = False
    return masks, xs


def _coil_masks(d: Derived, rots_deg, grid_mm: float = 0.05, with_axis: bool = False):
    """Boolean rasters of the coil at each rotation, on one shared grid
    covering all rotations (bbox of the outline swept 360 deg). with_axis
    also returns the grid coordinates (the same along x and y)."""
    if not np.isfinite(grid_mm) or grid_mm <= 0:
        raise ValueError("Capacitance grid spacing must be finite and positive")
    masks, xs = _coil_rasters(astuple(d), tuple(sorted(set(rots_deg))), float(grid_mm))
    if with_axis:
        return masks, grid_mm ** 2, xs
    return masks, grid_mm ** 2


def interface_capacitances(d: Derived, plan: WindingPlan, stack: Stackup,
                           grid_mm: float = 0.05,
                           palmer: bool = True) -> list:
    """Plate capacitance of every ADJACENT layer pair (nearest-neighbor
    only - farther pairs are screened by the intervening full-footprint
    copper). v7.0: "adjacent" means adjacent POPULATED layers - blank
    layers carry no copper and no screening, so the pair across a blank
    is kept, at its true (larger) separation.

    C = eps0 * er * A_overlap / s, with A_overlap estimated from the
    two rotated coil polygons on a raster, times Palmer's fringing factor
    for a strip of the track width w:
        kf = 1 + s/(pi*w) * (1 + ln(2*pi*w/s))
    Returns one dict per interface, top to bottom.
    """
    placements, _, _ = assemble_stack3d(d, plan, stack)
    order = sorted(placements, key=lambda q: q.layer)
    # v7.2: canonicalize chirality before rasterizing. A CCW plan's
    # rotations are exactly the negated CW ones, and overlap AREAS are
    # invariant under the mirror isometry - so evaluating the masks at
    # chi_sign*rot (the CW-equivalent geometry) removes raster-grid
    # asymmetry and makes a CCW twin report capacitances bit-identical
    # to its CW part. CW plans: chi_sign = +1, nothing changes.
    _sc = plan.chi_sign
    masks, cell = _coil_masks(d, {_sc * pl.rot_deg for pl in order},
                              grid_mm)
    cu_t = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0
    pitch = cu_t + stack.dielectric_mm
    w = d.r_out_win - d.r_in_win
    out = []
    for a, b in zip(order[:-1], order[1:]):
        # v7.0: dielectric separation from the actual layer indices, so
        # blank layers in between are honoured: n intervening blanks ->
        # s = (n+1)*diel + n*cu. With no blanks this is EXACTLY
        # dielectric_mm (bit-identical to v6.x). Palmer's factor is
        # evaluated per interface at its own s.
        sm = (b.layer - a.layer) * pitch - cu_t
        kf = (1 + sm / (np.pi * w) * (1 + np.log(2 * np.pi * w / sm))
              if palmer else 1.0)
        if kf <= 0:
            raise ValueError("The Palmer fringing approximation is outside its physical range at this "
                             "track width and spacing. Use palmer=False for the parallel-plate estimate.")
        A = float(np.count_nonzero(masks[_sc * a.rot_deg]
                                   & masks[_sc * b.rot_deg])) * cell
        C = EPS0_PF_MM * stack.er * A / sm * kf
        out.append({"layers": (a.layer + 1, b.layer + 1),
                    "pair": (a.winding, b.winding),
                    "kind": ("inter" if a.winding != b.winding else "intra"),
                    "area_mm2": A, "s_mm": sm, "C_pF": C})
    return out


# v7.9.1: what the adjacent-plate estimate leaves out. Two factors are set
# from Q3D one-net-per-layer runs on ER23 boards (an eleven-layer forward
# transformer and a ten-layer common-mode choke, 2 oz, 0.127 mm, er 3.4):
# 3.2 to 3.3 pF from each outer layer to the core, 0.33 to 0.53 pF from each
# inner layer, and 1.0 to 1.2 pF between sheets with one sheet between them.
CORE_EDGE_FACTOR = 0.8     # sheet edge to the post and leg walls: k * eps0 * wall length
SKIP_EDGE_FACTOR = 0.15    # around the edges of the sheet between: k * eps0 * er * edge length


def stray_capacitances(d: Derived, plan: WindingPlan, stack: Stackup,
                       core: CoreDims, pcb_bottom_clearance_mm: float = None,
                       grid_mm: float = 0.05, fill_er: float = 1.0,
                       t_adh_um: float = 0.0) -> dict:
    """Capacitances beside the adjacent plates (v7.9.1): every copper layer
    to the core, and copper layers that have one copper layer between them.

    To the core, per layer:
      face   the outermost copper layer on each side faces a back plate
             across the gap the board leaves in the window:
             eps0 * fill_er * A / gap * kf, A the copper under the plate
             (the plate's plan outline; the copper outside it faces
             nothing), kf Palmer's factor for the track width. The gap is
             air unless fill_er says otherwise (a filled gap raises it by
             its permittivity).
             v7.10.1: blank layers outside the outermost copper are board,
             not air. They lie in series with the gap,
                 eps0 * A * kf / (gap / fill_er + buried / er),
             kf still for the whole distance. Counted as air, the lower
             face of the forward example (one blank layer, 0.197 mm, under
             0.6785 mm of air) read 1.963 pF where the series gives 2.333.
      edge   every layer's edges face the center post and the inner walls
             of the outer legs: CORE_EDGE_FACTOR * eps0 * (post-side edge
             + the outer edge along the legs).
    One layer between: a sheet shields the two around it except through
    its own openings and around its edges:
      eps0 * er * A_open / s  +  SKIP_EDGE_FACTOR * eps0 * er * edge length
    with A_open the copper the two outer sheets share where the middle one
    has none (its slit, mostly), and s their spacing.
    Sheets further apart are left out (0.05 to 0.2 pF in the same runs).

    The board sits centered in the nominal window unless pcb_bottom_clearance_mm
    places it. A bondline lifts only the upper plate by t_adh_um, as in the
    3D geometry. The core is one conductor here; whether it floats or is
    tied down is decided where the matrix is reduced.
    Returns {"core_pF": {layer: pF}, "face_pF": {layer: pF}, "edge_pF",
    "skip": [{"layers": (a, b), "C_pF", "area_mm2", "s_mm"}], gaps, totals};
    "core_air_pF" is the part of each layer's core capacitance whose field
    energy lies outside the board (the edges, and the gap's share of a
    face), which carries none of the board's dielectric loss, and
    "buried_top_mm" / "buried_bottom_mm" the blank board over the outer
    copper on each side.
    """
    if not np.isfinite(t_adh_um) or t_adh_um < 0:
        raise ValueError("Adhesive thickness must be finite and nonnegative.")
    if not np.isfinite(fill_er) or fill_er < 1.0:
        raise ValueError("fill permittivity must be finite and at least 1")
    placements, _, _ = assemble_stack3d(d, plan, stack)
    order = sorted(placements, key=lambda q: q.layer)
    sc = plan.chi_sign
    masks, cell, xs = _coil_masks(d, {sc * pl.rot_deg for pl in order}, grid_mm,
                                  with_axis=True)
    cu_t = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0
    pitch = cu_t + stack.dielectric_mm
    layers_all = len(stack.layer_windings)
    height = stack_height_mm(layers_all, stack.cu_weight, stack.dielectric_mm)
    window = core.window_total_nom
    if pcb_bottom_clearance_mm is None:
        bottom = (window - height) / 2.0
    else:
        if not np.isfinite(pcb_bottom_clearance_mm):
            raise ValueError("PCB bottom clearance must be finite")
        bottom = pcb_bottom_clearance_mm
    top = window - height - bottom
    # A buried foil can have positive clearance even when the board itself
    # overlaps the yoke. Check the entire laminate before adding cover layers.
    if min(bottom, top) < -1e-9:
        raise ValueError("PCB bottom clearance and board thickness must fit in the core window.")
    top += t_adh_um * 1e-3
    w = d.r_out_win - d.r_in_win
    plate = _polygon_grid_mask(core_plate_outline_mmc(core, mmc=False), xs, xs)

    def fringe(spacing):
        return 1 + spacing / (np.pi * w) * (1 + np.log(2 * np.pi * w / spacing))

    face, gaps, buried_mm, face_air = {}, {}, {}, {}
    if order:
        first, last = order[0], order[-1]
        for pl, air, blanks, side in ((first, top, first.layer, "top"),
                                      (last, bottom, layers_all - 1 - last.layer, "bottom")):
            buried = blanks * pitch              # blank layers over the outer copper: board
            clear = air + buried                 # the distance to the plate
            gaps[side], buried_mm[side] = clear, buried
            if clear <= 0:
                raise ValueError("The stack does not fit in the core window: no gap between "
                                 "the %s copper layer and the core." % side)
            under = float(np.count_nonzero(masks[sc * pl.rot_deg] & plate)) * cell
            series = max(air, 0.0) / fill_er + buried / stack.er
            value = EPS0_PF_MM * under / series * max(fringe(clear), 1.0)
            face[pl.layer + 1] = face.get(pl.layer + 1, 0.0) + value
            face_air[pl.layer + 1] = (face_air.get(pl.layer + 1, 0.0)
                                      + value * (max(air, 0.0) / fill_er) / series)
    # edges: all the way round the post, and along the two outer legs
    leg_half_angle = np.arcsin(min(1.0, core.bd_nom / core.dout_nom))
    wall = 2 * np.pi * d.r_in_win + 4 * leg_half_angle * d.r_out_win
    edge = CORE_EDGE_FACTOR * EPS0_PF_MM * wall
    to_core = {pl.layer + 1: edge + face.get(pl.layer + 1, 0.0) for pl in order}
    in_air = {pl.layer + 1: edge + face_air.get(pl.layer + 1, 0.0) for pl in order}
    skip = []
    rim = 2 * np.pi * (d.r_in_win + d.r_out_win)
    for a, mid, b in zip(order, order[1:], order[2:]):
        spacing = (b.layer - a.layer) * pitch - cu_t
        open_area = float(np.count_nonzero(masks[sc * a.rot_deg] & masks[sc * b.rot_deg]
                                           & ~masks[sc * mid.rot_deg])) * cell
        value = (EPS0_PF_MM * stack.er * open_area / spacing
                 + SKIP_EDGE_FACTOR * EPS0_PF_MM * stack.er * rim)
        skip.append({"layers": (a.layer + 1, b.layer + 1), "pair": (a.winding, b.winding),
                     "C_pF": float(value), "area_mm2": open_area, "s_mm": spacing})
    return {"core_pF": to_core, "face_pF": face, "edge_pF": float(edge),
            "core_air_pF": in_air,
            "core_total_pF": float(sum(to_core.values())),
            "skip": skip, "skip_total_pF": float(sum(x["C_pF"] for x in skip)),
            "gap_top_mm": gaps.get("top"), "gap_bottom_mm": gaps.get("bottom"),
            "buried_top_mm": buried_mm.get("top"), "buried_bottom_mm": buried_mm.get("bottom"),
            "fill_er": fill_er}


def winding_capacitances(d: Derived, plan: WindingPlan, stack: Stackup,
                         f_hz: float = None, grid_mm: float = 0.05,
                         palmer: bool = True, core: CoreDims = None,
                         pcb_bottom_clearance_mm: float = None,
                         t_adh_um: float = 0.0) -> dict:
    """Inter- and intra-winding capacitances from the interface caps.

    v7.9.1, core=CoreDims: the pair, barrier and self values include the
    terms of stray_capacitances() - copper layers with one layer between
    them, and the path through the floating core - taken from the network
    of winding_capacitance_network(core=core), measured the same way.
    "plates_only" then keeps the adjacent-plate values, and "strays" the
    added terms. Without core the result is the adjacent-plate estimate,
    as in every earlier version.

    - C_pairs_pF: {(a, b): pF} lumped capacitance for every unordered
      winding PAIR, from the adjacent interfaces between them. With two
      secondaries this is what separates the barrier terms (P-S1, P-S2)
      from the output-to-output term (S1-S2).
    - C_iso_pF: the ISOLATION-BARRIER capacitance - windings shorted on
      themselves, measured primary group against secondary group, i.e.
      the sum of the role-crossing pairs. At one secondary this is
      identical to the v6.3 value; at two it excludes S1-S2, which is
      not a barrier term and is reported on its own.
    - per winding, C_self_pF: capacitance across that winding's terminals
      with every OTHER winding left floating, from the interface energy
      under a linear 0..1 V profile along the winding; each floating
      winding is one equipotential whose value comes from charge
      neutrality (energy minimization); C = 2E/V^2.

      v6.7 EXACT AZIMUTHAL PROFILE: a driven layer is not at one
      potential - it ramps 1/N over the turn, starting at its slit. The
      energy uses the exact second moment per interface:
        driven vs floater : (vmean - u)^2 + 1/(12 N^2)
        driven vs driven  : ((ta - tb)/N)^2 + g(1-g)/N^2,
                            g = slit-rotation offset / 360
        floater vs floater: (ua - ub)^2
      (uniform azimuthal area assumed; ramp handedness identical on all
      layers - both true on this platform's congruent rotated coils).
      The floating potentials depend only on the MEANS and are
      unchanged. The old mean-potential form dropped the variance
      terms, which are pure added energy: it strictly UNDERESTIMATED -
      by (1/3)/(2*dturn)^2 per driven-floater interface, i.e. +33% on a
      2-turn winding, +4% on 5 turns. Sub-percent only for N >~ 10.
    - if f_hz is given and tan_d > 0: equivalent parallel loss resistance
      R_p = 1/(2*pi*f*C*tan_d) for each reported capacitance.
      v7.10.1: C here is the part of the capacitance whose field energy
      lies in the board ("C_lossy_pF" beside each value, "C_iso_lossy_pF"
      for the barrier). The loss tangent is the board's, and the path
      through the core runs through air: a capacitance that is all air
      and core has no R_p from it (one layer alone, 0.237 pF, was given
      336 MOhm at 1 MHz and a tenth of that for ten times the loss
      tangent). The share is the sensitivity of the capacitance to the
      air terms, which is exact to first order in the loss tangent.

    Assumptions worth remembering when comparing to Maxwell:
    nearest-neighbor plates only, uniform azimuthal area distribution
    within an interface, no capacitance to the core (not modeled).
    """
    if f_hz is not None and (not np.isfinite(f_hz) or f_hz < 0):
        raise ValueError("Capacitance loss frequency must be finite and nonnegative.")
    ifaces = interface_capacitances(d, plan, stack, grid_mm, palmer)
    role_of = {w.name: w.role for w in plan.windings}
    C_pairs = {}
    for i in ifaces:
        if i["kind"] != "inter":
            continue
        key = tuple(sorted(i["pair"]))
        C_pairs[key] = C_pairs.get(key, 0.0) + i["C_pF"]
    C_iso = sum(v for (a, b), v in C_pairs.items()
                if role_of[a] != role_of[b])

    # node potentials: driven winding -> per-layer mean of linear
    # profile; rotation and turn index kept for the exact second moment
    placements, _, _ = assemble_stack3d(d, plan, stack)
    order = sorted(placements, key=lambda q: q.layer)
    pl_of = {pl.layer + 1: pl for pl in order}
    self_C = {}
    for wd in plan.windings:
        pot = {}
        for pl in order:
            if pl.winding == wd.name:
                pot[pl.layer + 1] = (pl.turn - 0.5) / wd.turns
        floaters = [w2.name for w2 in plan.windings if w2.name != wd.name]
        # Charge neutrality at each floating winding: sum C_ij(V_i - V_j)=0.
        # The populated-layer chain connects every winding to the drive.
        u = {}
        if floaters:
            idx = {name: i for i, name in enumerate(floaters)}
            G = np.zeros((len(floaters), len(floaters)))
            rhs = np.zeros(len(floaters))
            for interface in ifaces:
                wa, wb = interface["pair"]
                if wa == wb:
                    continue
                la, lb = interface["layers"]
                C = interface["C_pF"]
                for node, neighbor, other_layer in ((wa, wb, lb), (wb, wa, la)):
                    if node == wd.name:
                        continue
                    row = idx[node]
                    G[row, row] += C
                    if neighbor == wd.name:
                        rhs[row] += C * pot[other_layer]
                    else:
                        G[row, idx[neighbor]] -= C
            try:
                potentials = np.linalg.solve(G, rhs)
            except np.linalg.LinAlgError as exc:
                raise ValueError("floating winding has no capacitive path to the driven winding") from exc
            u = dict(zip(floaters, potentials.tolist()))
        E = 0.0
        N = float(wd.turns)
        for i in ifaces:
            (la, lb), (wa, wb) = i["layers"], i["pair"]
            da, db = (wa == wd.name), (wb == wd.name)
            va = pot[la] if da else u[wa]
            vb = pot[lb] if db else u[wb]
            m2 = (va - vb) ** 2                    # mean-difference term
            if da and db:                          # driven vs driven
                g = ((pl_of[lb].rot_deg - pl_of[la].rot_deg) / 360.0) % 1.0
                m2 += g * (1.0 - g) / N ** 2
            elif da or db:                         # driven vs floater
                m2 += 1.0 / (12.0 * N ** 2)
            E += 0.5 * i["C_pF"] * m2
        self_C[wd.name] = {"C_self_pF": 2 * E,
                           "floating_potentials": dict(u)}

    out = {"interfaces": ifaces, "C_iso_pF": C_iso,
           "C_pairs_pF": C_pairs, "self": self_C,
           "er": stack.er, "tan_d": stack.tan_d, "strays": None, "plates_only": None}
    if core is not None:
        whole = winding_capacitance_network(d, plan, stack, grid_mm, palmer, core=core,
                                            pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                                            t_adh_um=t_adh_um)
        seen = whole["seen"]
        out["plates_only"] = {"C_iso_pF": C_iso, "C_pairs_pF": dict(C_pairs),
                              "self": {n: v["C_self_pF"] for n, v in self_C.items()}}
        out["strays"] = whole["strays"]
        out["network"] = whole                   # the terminal network these values are read from
        scale = max([abs(v) for v in seen.values()] + [1e-30])
        C_pairs = {}
        for key, value in seen.items():
            if isinstance(key, tuple) and value > 1e-9 * scale:
                C_pairs[tuple(sorted(key))] = float(value)
        C_iso = float(seen.get("barrier", 0.0))
        for name in self_C:
            self_C[name]["C_self_pF"] = float(seen[name])
        out["C_pairs_pF"], out["C_iso_pF"] = C_pairs, C_iso
    # v7.10.1: the part of each capacitance that lies in the board. A lossy capacitor is
    # c (1 - j tan_d); to first order the loss of a network of them is the sum over its
    # capacitors of tan_d x c x dC/dc, and the air capacitors have no tan_d. Scaling
    # them by 1 +/- h gives their share of C as a slope.
    lossy_iso = C_iso
    lossy_self = {name: r["C_self_pF"] for name, r in self_C.items()}
    if core is not None and out["strays"]:
        h = 1e-3
        up, down = (winding_capacitance_network(d, plan, stack, grid_mm, palmer, core=core,
                                                pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                                                t_adh_um=t_adh_um, air_scale=1.0 + step)["seen"] for step in (h, -h))
        in_air = {key: (up[key] - down[key]) / (2.0 * h) for key in up}
        lossy_iso = max(C_iso - in_air.get("barrier", 0.0), 0.0) if C_iso > 0 else 0.0
        lossy_self = {name: max(r["C_self_pF"] - in_air[name], 0.0) for name, r in self_C.items()}
    out["C_iso_lossy_pF"] = float(lossy_iso)
    for name, r in self_C.items():
        r["C_lossy_pF"] = float(lossy_self[name])
    if f_hz and stack.tan_d > 0:
        w0 = 2 * np.pi * f_hz
        if C_iso > 0 and lossy_iso > 1e-9 * C_iso:     # v7.0: no barrier -> no R_p_iso
            out["R_p_iso_ohm"] = 1.0 / (w0 * lossy_iso * 1e-12 * stack.tan_d)
        for name, r in self_C.items():
            if r["C_self_pF"] > 0 and lossy_self[name] > 1e-9 * r["C_self_pF"]:
                r["R_p_ohm"] = 1.0 / (w0 * lossy_self[name] * 1e-12
                                      * stack.tan_d)
    return out


def winding_capacitance_network(d: Derived, plan: WindingPlan, stack: Stackup,
                                grid_mm: float = 0.05, palmer: bool = True,
                                core: CoreDims = None,
                                pcb_bottom_clearance_mm: float = None,
                                air_scale: float = 1.0,
                                t_adh_um: float = 0.0) -> dict:
    """Capacitances between the winding TERMINALS, from the field energy
    of the interfaces with every winding carrying its own voltage (v7.8).

    winding_capacitances() drives one winding at a time and lets the
    others float as equipotentials. Here all windings are driven at once:
    the potential of winding k rises linearly from its IN terminal to its
    OUT terminal, 1/N_k per turn and linearly with azimuth inside a turn,
    starting at the layer's slit - the same profile, on every layer. The
    potential difference across an interface is then linear in the 2n
    terminal voltages v at every azimuth, d(y) = a(y).v, so the stored
    energy of the stack is a quadratic form

        W = 1/2 v' C v,     C = sum over interfaces  C_if * int_0^1 a a' dy

    a(y) is piecewise linear with one break where the lower layer's slit
    sits (offset g of a turn), so Simpson's rule on [0, g] and [g, 1] is
    exact. Every row of C sums to zero, because only differences matter:
    C is the nodal matrix of a network with one capacitor between every
    two terminals, of value -C[i, j]. For two windings that is the
    six-capacitor model. Single capacitors can be negative - typically
    the one across a winding when the windings are interleaved; the
    network as a whole stores positive energy.

    Why it matters: the charge that passes from one winding to another
    depends on BOTH winding voltages and on which ends face each other.
    A pair capacitance lumped between two terminals cannot give that; this
    network does, within the interface model.

    Reduced the way winding_capacitances() measures, the network returns
    the same numbers: tie each winding's terminals together for C_pairs
    and C_iso; tie the terminals of every other winding together and let
    them float for C_self.

    Same model limits as winding_capacitances(): nearest-neighbour plates,
    uniform azimuthal area, voltage proportional to turn position, and no
    capacitance to the core.

    v7.9.1, core=CoreDims: the energy of stray_capacitances() is added -
    copper layers with one layer between them, and every layer to the
    core, which floats (it carries no net charge). The result is still a
    network between the winding terminals alone, built by
    reduce_layer_capacitance() from layer_capacitance_matrix(core=core).
    "strays" holds the added terms and "seen" the barrier, pair and self
    values of the whole network.

    Returns {"terminals": [...], "C_pF": 2n x 2n array, "branches_pF":
    {(terminal_i, terminal_j): pF}, "interfaces": the interface list}.
    """
    if core is not None:
        layers = layer_capacitance_matrix(d, plan, stack, grid_mm, palmer, core=core,
                                          pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                                          t_adh_um=t_adh_um, air_scale=air_scale)
        held = reduce_layer_capacitance(layers["names"], layers["C_pF"], d, plan, stack,
                                        core="floating")
        names_t, matrix = held["terminals"], held["C_pF"]
        return {"terminals": names_t, "C_pF": matrix,
                "branches_pF": {(names_t[i], names_t[j]): float(-matrix[i, j])
                                for i in range(len(names_t))
                                for j in range(i + 1, len(names_t))},
                "interfaces": layers["interfaces"], "strays": layers["strays"],
                "seen": held["seen"]}
    ifaces = interface_capacitances(d, plan, stack, grid_mm, palmer)
    placements, _, _ = assemble_stack3d(d, plan, stack)
    pl_of = {pl.layer + 1: pl for pl in placements}
    turns = {w.name: float(w.turns) for w in plan.windings}
    terminals = [w.name + end for w in plan.windings for end in ("_IN", "_OUT")]
    col = {t: k for k, t in enumerate(terminals)}
    C = np.zeros((len(terminals), len(terminals)))

    def difference(upper, lower, y, x_lower):
        """Coefficients of (upper - lower) potential in the terminal voltages
        at a point y of a turn from the upper slit, x_lower from the lower."""
        a = np.zeros(len(terminals))
        for pl, x, sign in ((upper, y, 1.0), (lower, x_lower, -1.0)):
            s = (pl.turn - 1 + x) / turns[pl.winding]        # 0 at IN, 1 at OUT
            a[col[pl.winding + "_IN"]] += sign * (1.0 - s)
            a[col[pl.winding + "_OUT"]] += sign * s
        return a

    for it in ifaces:
        upper, lower = pl_of[it["layers"][0]], pl_of[it["layers"][1]]
        g = ((lower.rot_deg - upper.rot_deg) / 360.0) % 1.0
        moment = np.zeros_like(C)
        # the lower layer's own turn position is y - g, wrapped into [0, 1)
        for y0, y1, shift in ((0.0, g, 1.0 - g), (g, 1.0, -g)):
            if y1 > y0:
                for y, weight in ((y0, 1.0), (0.5 * (y0 + y1), 4.0), (y1, 1.0)):
                    a = difference(upper, lower, y, y + shift)
                    moment += (y1 - y0) / 6.0 * weight * np.outer(a, a)
        C += it["C_pF"] * moment
    C = 0.5 * (C + C.T)
    branches = {(terminals[i], terminals[j]): float(-C[i, j])
                for i in range(len(terminals)) for j in range(i + 1, len(terminals))}
    return {"terminals": terminals, "C_pF": C, "branches_pF": branches,
            "interfaces": ifaces, "strays": None}


# ------------------------------------------------------------------------------
# 12b. LAYER CAPACITANCE MATRIX -> WINDING TERMINALS  (v7.9)
# ------------------------------------------------------------------------------
# A field solver that is given one net per copper layer returns the
# capacitance between every two layers (and to the core, and to ground). The
# functions below read such a matrix and reduce it to the capacitors between
# the winding terminals - the network of winding_capacitance_network(), built
# from extracted layer capacitances instead of the plate estimate.
_CAP_UNIT_PF = {"f": 1e12, "farad": 1e12, "mf": 1e9, "uf": 1e6, "nf": 1e3,
                "pf": 1.0, "ff": 1e-3, "af": 1e-6}
# v7.10.1: what read_capacitance_matrix() refuses, and how it knows its own file
_C_UNITS = re.compile(r"\bC\s*Units?\s*:\s*([A-Za-z]+)")
_OTHER_UNITS = re.compile(r"\b([LRGZ])\s*Units?\s*:\s*([A-Za-zµ]+)", re.I)
_OTHER_MATRIX_TITLE = re.compile(
    r"^(?:(?:AC|DC|DCPlus|DC\s*\+\s*AC)\s+)?(?:Inductance|Resistance|Conductance|Impedance|"
    r"Admittance|Reluctance)\s+Matrix\b[^\t,0-9]*$", re.I)
CAP_MATRIX_SLACK = 0.02            # historical row-sum screen, independent of passivity
EXPECTED_FILE_MARK = "ANALYTIC EXPECTATION"


def layer_capacitance_matrix(d: Derived, plan: WindingPlan, stack: Stackup,
                             grid_mm: float = 0.05, palmer: bool = True,
                             core: CoreDims = None,
                             pcb_bottom_clearance_mm: float = None,
                             core_net: bool = True, air_scale: float = 1.0,
                             t_adh_um: float = 0.0) -> dict:
    """The toolkit's own estimate as a layer-by-layer matrix: one net per
    copper layer, named as the AEDT builds name them, in the Maxwell form
    (diagonal = sum of the couplings of that layer, off-diagonal = minus
    the coupling).

    core=None: adjacent copper layers only, nothing to the core or to
    ground, so every row sums to zero (the v7.9.0 estimate).
    core=CoreDims (v7.9.1): the terms of stray_capacitances() as well -
    copper layers with one layer between them, and every layer to the
    core, which is the last net, "CORE". Rows still sum to zero: nothing
    reaches a ground. core_net=False leaves the core out again (a model
    solved without its core) and keeps the layers with one layer between.
    air_scale (v7.10.1) multiplies the part of every core capacitance
    whose field lies outside the board; winding_capacitances() moves it to
    find how much of a capacitance the board's loss tangent applies to.

    Returns {"names": [...], "C_pF": n x n array, "interfaces": [...],
    "strays": stray_capacitances() or None, "core_net": bool}.
    """
    ifaces = interface_capacitances(d, plan, stack, grid_mm, palmer)
    placements, _, _ = assemble_stack3d(d, plan, stack)
    order = sorted(placements, key=lambda pl: pl.layer)
    row = {pl.layer + 1: k for k, pl in enumerate(order)}
    extra = None
    if core is not None:
        extra = stray_capacitances(d, plan, stack, core, pcb_bottom_clearance_mm, grid_mm,
                                    t_adh_um=t_adh_um)
    with_core = bool(extra) and core_net
    size = len(order) + (1 if with_core else 0)
    C = np.zeros((size, size))

    def couple(i, j, value):
        C[i, i] += value
        C[j, j] += value
        C[i, j] -= value
        C[j, i] -= value

    for it in ifaces:
        couple(row[it["layers"][0]], row[it["layers"][1]], it["C_pF"])
    names = [layer_net_name(pl) for pl in order]
    if extra:
        for it in extra["skip"]:
            couple(row[it["layers"][0]], row[it["layers"][1]], it["C_pF"])
    if with_core:
        for layer, value in extra["core_pF"].items():
            couple(row[layer], size - 1, value + (air_scale - 1.0) * extra["core_air_pF"][layer])
        names.append("CORE")
    return {"names": names, "C_pF": C, "interfaces": ifaces, "strays": extra,
            "core_net": with_core}


def _passive_layer_capacitance(matrix):
    """Avoid hiding an indefinite winding block behind a large unrelated net."""
    if not np.isfinite(matrix).all() or not np.allclose(matrix, matrix.T, rtol=1e-10, atol=0.):
        raise ValueError("The layer capacitance matrix must be finite and symmetric.")
    diagonal = np.diag(matrix)
    if (diagonal < 0).any() or np.any(matrix[diagonal == 0] != 0):
        raise ValueError("A coupled net needs a positive diagonal capacitance.")
    # Text rounding can leave tiny negative shunts on a floating network.
    # Repair only those shunts and never mutate an imported caller array.
    deficit = -matrix.sum(axis=1)
    adjust = (deficit > 0) & (deficit <= 1e-6 * diagonal)
    if adjust.any():
        matrix = matrix + np.diag(np.where(adjust, deficit, 0.))
    scale = np.sqrt(np.where(diagonal > 0, diagonal, 1.))
    normalized = matrix / scale[:, None] / scale[None, :]
    if matrix.size and np.linalg.eigvalsh(normalized)[0] < -1e-10:
        raise ValueError("The capacitance matrix would store negative energy. "
                         "Check the exported units, signs and numeric precision.")
    return matrix


def read_capacitance_matrix(path: str, unit: str = None) -> dict:
    """Read a capacitance matrix written by Q3D (Results > Solution Data >
    Matrix > Export Matrix) or pasted from its matrix table.

    Accepted: the full export (header lines, "Capacitance Matrix", the
    table, then other sections) or the table alone under any title line;
    cells separated by tabs, commas or spaces; the Maxwell form (negative
    off-diagonals) or the SPICE form (two-terminal values, all positive),
    which is converted. The unit comes from `unit` when given, else from a
    "C Units:" line in the file, else it is taken as pF unless the numbers
    are plainly in farads; "unit_from" says which. (reduce_q3d_layer_matrix()
    goes one step further for a file without a unit: see there.)

    v7.10.1: three things are checked before a number is handed on.
      - the quantity: a file whose table stands under another matrix title
        (Inductance Matrix, Resistance Matrix, ...) or that states L, R or
        G units and no C unit is refused, whatever its numbers look like;
      - the physics: in the Maxwell form every net's row sum is its
        capacitance to the reference and the matrix is the stored energy,
        so check the row sums and independently require nonnegative
        energy. Sub-ppm shunt deficits from rounded text are treated
        as zero, as in the distributed capacitance model.
      - the origin: "origin" is "expected" for a file this toolkit wrote
        itself (write_q3d_expected_layer_matrix() heads it ANALYTIC
        EXPECTATION), "solve" otherwise. Reading the toolkit's own file
        back compares the estimate with itself.

    Returns {"names": [...], "C_pF": Maxwell-form array, "unit": str,
    "unit_from": "argument" | "file" | "assumed", "form": "Maxwell" |
    "SPICE", "origin": "solve" | "expected"}. Raises ValueError when no
    square labelled table is found or the table is not a capacitance matrix.
    """
    with open(path, "rb") as f:
        raw = f.read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16", errors="replace")
    else:
        text = raw.decode("utf-8-sig", errors="replace")
    lines = [ln.rstrip("\r") for ln in text.split("\n")]

    def cells(ln):
        parts = ln.split("\t") if "\t" in ln else ln.split(",") if "," in ln else ln.split()
        return [c.strip() for c in parts if c.strip()]

    def number(token, decimal_comma):
        if decimal_comma:
            token = token.replace(",", ".")
        value = float(token)
        if not np.isfinite(value):
            raise ValueError(token)
        return value

    def table_at(k):
        names = cells(lines[k])
        n = len(names)
        if n < (1 if titles else 2) or len(set(names)) != n:
            return None
        rows, k2 = {}, k + 1
        while len(rows) < n and k2 < len(lines):
            ln = lines[k2]
            k2 += 1
            if not ln.strip():
                continue
            c = cells(ln)
            if len(c) != n + 1 or c[0] not in names or c[0] in rows:
                return None
            try:
                rows[c[0]] = [number(t, "\t" in ln) for t in c[1:]]
            except ValueError:
                return None
        if len(rows) < n:
            return None
        return names, np.array([rows[nm] for nm in names])

    titles = [k for k, ln in enumerate(lines)
              if ln.strip().lower() == "capacitance matrix"]
    name = os.path.basename(str(path))
    if not titles:
        # v7.10.1: a table under another quantity's title is not read as capacitance
        other = next((ln.strip() for ln in lines if _OTHER_MATRIX_TITLE.match(ln.strip())), None)
        if other:
            raise ValueError(
                "%s holds a table headed \"%s\" and none headed \"Capacitance Matrix\". "
                "Export the capacitance matrix of the CG solve." % (name, other))
        units = next((hit for ln in lines for hit in [_OTHER_UNITS.search(ln)] if hit), None)
        if units and not any(_C_UNITS.search(ln) for ln in lines):
            raise ValueError(
                "%s states %s Units (%s) and no C Units, so its table is not a capacitance "
                "matrix." % (name, units.group(1).upper(), units.group(2)))
    starts = ([k for t in titles for k in range(t + 1, min(t + 4, len(lines)))]
              if titles else range(len(lines)))
    found = None
    for k in starts:
        if lines[k].strip():
            found = table_at(k)
            if found or titles:
                break
    if found is None:
        raise ValueError(
            "No capacitance matrix found in %s. Expected a square table with the "
            "net names across the top and down the side, as Q3D's Export Matrix "
            "writes it." % os.path.basename(str(path)))
    names, M = found

    stated = None
    for ln in lines:
        hit = _C_UNITS.search(ln)
        if hit:
            stated = hit.group(1)
            break
    size = float(np.abs(M).max())
    if size <= 0:
        raise ValueError("The capacitance matrix holds only zeros.")
    if unit is not None:
        label, unit_from = unit, "argument"
    elif stated is not None:
        label, unit_from = stated, "file"
    else:
        label, unit_from = ("F" if size < 1e-6 else "pF"), "assumed"
    if label.lower() not in _CAP_UNIT_PF:
        raise ValueError("Capacitance unit %r is not one of F, mF, uF, nF, pF, fF, aF."
                         % label)
    M = M * _CAP_UNIT_PF[label.lower()]

    if np.abs(M - M.T).max() > 1e-3 * np.abs(M).max():
        raise ValueError("The table is not symmetric, so it is not a capacitance matrix.")
    M = 0.5 * (M + M.T)
    off = M[~np.eye(len(names), dtype=bool)]
    stray = 1e-3 * np.abs(off).max() if off.size else 0.0
    if not off.size or (off.sum() <= 0 and off.max() <= stray):
        form = "Maxwell"
    elif off.sum() > 0 and off.min() >= -stray:
        form = "SPICE"                # two-terminal values: C[i][i] is to ground
        M = np.diag(M.sum(axis=1)) - (M - np.diag(np.diag(M)))
    else:
        raise ValueError(
            "The off-diagonal values have mixed signs: neither the Maxwell form "
            "(all negative) nor the SPICE form (all positive) of a capacitance matrix.")
    # v7.10.1: what no set of conductors can have is not passed on
    diagonal = np.diag(M)
    rows = M.sum(axis=1)
    worst = int(np.argmin(rows - (-CAP_MATRIX_SLACK) * np.abs(diagonal)))
    if diagonal.min() < 0 or rows[worst] < -CAP_MATRIX_SLACK * abs(diagonal[worst]):
        raise ValueError(
            "This is not the capacitance matrix of a set of conductors: net %s would hold "
            "%.4g pF to all the others and the reference together, which cannot be negative "
            "(its own coefficient is %.4g pF). Check that the table is the capacitance "
            "matrix of the solve, complete and in one form."
            % (names[worst], rows[worst], diagonal[worst]))
    M = _passive_layer_capacitance(M)
    origin = "expected" if any(EXPECTED_FILE_MARK in ln for ln in lines[:12]) else "solve"
    return {"names": names, "C_pF": M, "unit": label, "unit_from": unit_from,
            "form": form, "origin": origin}


def _terminal_network(order: list, C: np.ndarray, plan: WindingPlan,
                      profile: bool) -> np.ndarray:
    """Terminal matrix (Maxwell form) of a net matrix C whose first
    len(order) rows are the copper layers `order` (placements, top down)
    and whose remaining rows are core nets, left floating.

    Stored energy, with u the terminal voltages and V_p the potential of
    net p:   W = 1/2 sum_{p<q} c_pq <(V_p - V_q)^2> + 1/2 sum_p c_p0 <V_p^2>
    where c_pq = -C[p][q], c_p0 is the row sum (capacitance to the
    reference) and <> averages around the turn. A layer's potential is
    linear in u. profile=True lets it rise along the turn from the layer's
    slit, as winding_capacitance_network() does, with every capacitance
    spread evenly around the turn; profile=False holds each layer at its
    mean, which is what the matrix alone supports. A core net has one
    potential of its own; it is removed by requiring that it carries no
    net charge."""
    turns = {w.name: float(w.turns) for w in plan.windings}
    terminals = [w.name + end for w in plan.windings for end in ("_IN", "_OUT")]
    col = {t: k for k, t in enumerate(terminals)}
    n_t, n_l = len(terminals), len(order)

    def weights(pl, x):
        a = np.zeros(n_t)
        s = (pl.turn - 1 + x) / turns[pl.winding]            # 0 at IN, 1 at OUT
        a[col[pl.winding + "_IN"]] = 1.0 - s
        a[col[pl.winding + "_OUT"]] = s
        return a

    def moment(f, y0, y1):                # Simpson: exact, f is linear in y
        out = np.zeros((n_t, n_t))
        for y, weight in ((y0, 1.0), (0.5 * (y0 + y1), 4.0), (y1, 1.0)):
            a = f(y)
            out += (y1 - y0) / 6.0 * weight * np.outer(a, a)
        return out

    mean = [weights(pl, 0.5) for pl in order]
    own = [moment(lambda y, pl=pl: weights(pl, y), 0.0, 1.0) if profile
           else np.outer(m, m) for pl, m in zip(order, mean)]
    T = np.zeros((n_t, n_t))
    for i in range(n_l):
        for j in range(i + 1, n_l):
            c = -C[i, j]
            if c == 0.0:
                continue
            if not profile:
                T += c * np.outer(mean[i] - mean[j], mean[i] - mean[j])
                continue
            upper, lower = order[i], order[j]
            g = ((lower.rot_deg - upper.rot_deg) / 360.0) % 1.0
            # the lower layer's own turn position is y - g, wrapped into [0, 1)
            for y0, y1, shift in ((0.0, g, 1.0 - g), (g, 1.0, -g)):
                if y1 > y0:
                    T += c * moment(lambda y: weights(upper, y) - weights(lower, y + shift),
                                    y0, y1)
        # what is left of the row among the layers: to the core and to the reference
        T += C[i, :n_l].sum() * own[i]
    if len(C) > n_l:
        cross = sum(np.outer(mean[i], C[i, n_l:]) for i in range(n_l))
        # pinv: a core net that couples to nothing has a zero row and no say
        T -= cross @ np.linalg.pinv(C[n_l:, n_l:]) @ cross.T
    return 0.5 * (T + T.T)


def reduce_layer_capacitance(names: list, C_pF, d: Derived, plan: WindingPlan,
                             stack: Stackup, core: str = "floating",
                             reference: str = "floating") -> dict:
    """Reduce a layer-by-layer capacitance matrix to the winding terminals.

    names / C_pF: the nets and their Maxwell-form matrix in pF, as
    read_capacitance_matrix() returns them. The nets are told apart by
    name: a copper layer ends in _L<number> (P1_t1_L02; when the name has
    that toolkit form, winding and turn are checked against this design),
    a core net starts with CORE, and CHASSIS / GND / GROUND / SHIELD /
    CASE / EARTH nets are taken as the reference and dropped. Every
    populated layer of the stack must be there exactly once.

    core="floating" (default) removes the core nets by requiring that they
    carry no net charge; core="grounded" makes them part of the reference.

    reference (v7.10.1) says what the reference itself does in the values
    "seen" from outside. The reference is one conductor: the ground nets,
    the solver's own reference (its far boundary) and a core that was made
    part of it.
      "floating" (default)  it carries no net charge and takes the
                 potential that follows from that: an isolated part on a
                 bench. Two windings that each reach it are coupled
                 THROUGH it, in series (10 pF direct and 20 pF from each
                 to one isolated conductor read 20 pF, not 10).
      "grounded" it is held at zero. Between windings "seen" is then what
                 passes directly from one to the other, as a guarded
                 bridge reads it; a winding's self value has its OUT end
                 on the reference. What each terminal holds to the
                 reference is in "to_reference_pF" either way.
    Up to v7.10.0 the paths to the reference were struck out of "seen"
    under the name of an open reference, which is neither of the two.

    Two reductions are returned, as Maxwell-form matrices over
    "terminals" (P1_IN, P1_OUT, ...), in pF:
      "C_pF"       the voltage rising around each turn - the definition of
                   winding_capacitance_network(), so directly comparable
                   with it and usable in its place
      "C_mean_pF"  every layer at its mean voltage - what the matrix alone
                   supports, each layer being one potential in the solve
    The two agree on every charge that passes between windings and differ
    in the energy held inside a winding. The capacitor between terminals i
    and j is -C[i][j]; a row sum is that terminal's capacitance to the
    reference (ground at infinity, a ground net, a grounded core).

    Also returned: "capacitors" (the same values under the names the
    LTspice export uses), "seen" (barrier, pair and self capacitance as
    winding_capacitances() defines them, with the reference left open),
    "interfaces", "nonadjacent", "core" and "reference" (its "treated_as"
    is the choice above).
    """
    if core not in ("floating", "grounded"):
        raise ValueError('core must be "floating" or "grounded"')
    if reference not in ("floating", "grounded"):
        raise ValueError('reference must be "floating" or "grounded"')
    C_pF = np.asarray(C_pF, dtype=float)
    if C_pF.shape != (len(names), len(names)):
        raise ValueError("The matrix must be square, one row per net.")
    C_pF = _passive_layer_capacitance(C_pF)
    placements, _, _ = assemble_stack3d(d, plan, stack)
    order = sorted(placements, key=lambda pl: pl.layer)
    by_layer = {pl.layer + 1: pl for pl in order}
    row_of, core_rows, ground, unknown, unchecked = {}, [], [], [], []
    for k, nm in enumerate(names):
        hit = re.search(r"_L0*(\d+)$", nm, re.I)
        if hit:
            no = int(hit.group(1))
            if no in row_of:
                raise ValueError("Two nets claim layer %d: %s and %s."
                                 % (no, names[row_of[no]], nm))
            row_of[no] = k
            pl = by_layer.get(no)
            own = re.match(r"(.+)_t(\d+)_L\d+$", nm, re.I)
            if pl is not None and own is None:
                unchecked.append(nm)
            elif pl is not None and (own.group(1), int(own.group(2))) != (pl.winding, pl.turn):
                raise ValueError(
                    "Net %s does not belong to this design, where layer %d is turn %d "
                    "of %s. The matrix comes from another stack."
                    % (nm, no, pl.turn, pl.winding))
        elif nm.upper().startswith("CORE"):
            core_rows.append(k)
        elif re.match(r"(CHASSIS|GND|GROUND|SHIELD|CASE|EARTH)", nm, re.I):
            ground.append(nm)
        else:
            unknown.append(nm)
    if unknown and set(unknown) <= {w.name for w in plan.windings}:
        raise ValueError(
            "This matrix has one net per winding (%s), which holds each winding at one "
            "potential. The reduction needs one net per copper layer: export the Q3D "
            "script with one net per layer and solve that model." % ", ".join(unknown))
    if unknown:
        raise ValueError(
            "Nets not recognised: %s. A copper layer must end in _L<number>, a core "
            "net start with CORE, a ground net be called CHASSIS or GND."
            % ", ".join(unknown))
    missing = sorted(set(by_layer) - set(row_of))
    extra = sorted(set(row_of) - set(by_layer))
    if missing or extra:
        raise ValueError(
            "The matrix does not hold one net for every copper layer of this design"
            + ("; no net for layer %s" % ", ".join(map(str, missing)) if missing else "")
            + ("; layer %s is not a copper layer here" % ", ".join(map(str, extra))
               if extra else "")
            + ". Two layers that still touch in the model share one net.")
    layer_rows = [row_of[pl.layer + 1] for pl in order]
    floating = core_rows if core == "floating" else []
    keep = layer_rows + floating
    C = C_pF[np.ix_(keep, keep)]
    n_l = len(order)

    terminals = [w.name + end for w in plan.windings for end in ("_IN", "_OUT")]
    T = {flag: _terminal_network(order, C, plan, flag) for flag in (True, False)}

    def seen(M):
        """Barrier, pair and self values of a terminal matrix, with the
        reference floating (no net charge on it) or grounded."""
        to_ref = M.sum(axis=1)
        # a terminal cannot hold less than nothing to the reference: below zero is the
        # noise of a solve, and it is not carried into a series path
        shunt = np.clip(to_ref, 0.0, None)
        lap = M - np.diag(to_ref) + np.diag(shunt)
        if reference == "floating" and shunt.sum() > 1e-12 * max(np.abs(M).max(), 1e-30):
            lap = lap - np.outer(shunt, shunt) / shunt.sum()
        idx = {w.name: (2 * k, 2 * k + 1) for k, w in enumerate(plan.windings)}
        out = {}
        prim = [i for w in plan.of_role("primary") for i in idx[w.name]]
        sec = [i for w in plan.of_role("secondary") for i in idx[w.name]]
        if prim and sec:
            out["barrier"] = float(-lap[np.ix_(prim, sec)].sum())
        ws = [w.name for w in plan.windings]
        for a in range(len(ws)):
            for b in range(a + 1, len(ws)):
                out[(ws[a], ws[b])] = float(-lap[np.ix_(idx[ws[a]], idx[ws[b]])].sum())
        for nm in ws:
            x = np.zeros(len(terminals))
            x[idx[nm][0]] = 1.0
            value = float(x @ lap @ x)
            rest = [o for o in ws if o != nm]
            if rest:
                level = np.zeros((len(terminals), len(rest)))
                for k, o in enumerate(rest):
                    level[list(idx[o]), k] = 1.0
                pull = level.T @ lap @ x
                value -= float(pull @ np.linalg.lstsq(level.T @ lap @ level, pull,
                                                      rcond=None)[0])
            out[nm] = value
        return out

    capacitors = []
    ends = {"_IN": "i", "_OUT": "o"}
    for i, ti in enumerate(terminals):
        for j in range(i + 1, len(terminals)):
            tj = terminals[j]
            wi, wj = ti.rsplit("_", 1)[0], tj.rsplit("_", 1)[0]
            name = ("C_" + wi) if wi == wj else "C_%s%s_%s%s" % (
                wi, ends[ti[len(wi):]], wj, ends[tj[len(wj):]])
            capacitors.append({"name": name, "nodes": (ti, tj),
                               "pF": float(-T[True][i, j]),
                               "mean_pF": float(-T[False][i, j])})
    adjacent = []
    for a, b in zip(order, order[1:]):
        adjacent.append({"layers": (a.layer + 1, b.layer + 1), "pair": (a.winding, b.winding),
                         "turns": (a.turn, b.turn),
                         "C_pF": float(-C[order.index(a), order.index(b)])})
    far = [((order[i].layer + 1, order[j].layer + 1), float(-C[i, j]))
           for i in range(n_l) for j in range(i + 2, n_l)]
    to_core = None
    if core_rows:
        to_core = {"nets": [names[k] for k in core_rows], "treated_as": core,
                   "layers_pF": {pl.layer + 1: float(-C_pF[row_of[pl.layer + 1], core_rows].sum())
                                 for pl in order}}
        to_core["total_pF"] = float(sum(to_core["layers_pF"].values()))
    # to the reference: what is left of a layer's row among the layers and the
    # core, which is its coupling to ground nets and to the solver's own reference
    held = layer_rows + core_rows
    reference_pF = {pl.layer + 1: float(C_pF[row_of[pl.layer + 1], held].sum()) for pl in order}
    return {
        "terminals": terminals, "C_pF": T[True], "C_mean_pF": T[False],
        "capacitors": capacitors,
        "to_reference_pF": {t: float(T[True][k].sum()) for k, t in enumerate(terminals)},
        "seen": seen(T[True]), "seen_mean": seen(T[False]),
        "layers": [{"net": names[row_of[pl.layer + 1]], "layer": pl.layer + 1,
                    "winding": pl.winding, "turn": pl.turn} for pl in order],
        "interfaces": adjacent,
        "nonadjacent": {"total_pF": float(sum(c for _, c in far)),
                        "largest": sorted(far, key=lambda item: -abs(item[1]))[:3],
                        "pairs_pF": dict(far)},
        "core": to_core,
        "reference": {"nets": ground, "layers_pF": reference_pF,
                      "total_pF": float(sum(reference_pF.values())),
                      "treated_as": reference},
        "unchecked_names": unchecked,
    }


def reduce_q3d_layer_matrix(matrix_path: str, d: Derived, plan: WindingPlan,
                            stack: Stackup, core: str = "floating",
                            unit: str = None, grid_mm: float = 0.05,
                            palmer: bool = True, core_dims: CoreDims = None,
                            pcb_bottom_clearance_mm: float = None,
                            reference: str = "floating",
                            unit_required: bool = False,
                            t_adh_um: float = 0.0) -> dict:
    """Read a Q3D layer matrix, reduce it to the winding terminals and set
    it beside this toolkit's own estimate of the same quantities.

    Returns the reduction of reduce_layer_capacitance() under "fea", the
    same reduction of layer_capacitance_matrix() under "app" (its "C_pF"
    is the network of winding_capacitance_network()), what was read under
    "source", and "report": the comparison as text.

    A file that states no unit is read as pF (or F). When that puts the
    neighbouring layers more than ten times off this toolkit's estimate,
    the unit that fits is used instead and source["unit_from"] is "fitted".

    v7.9.1, core_dims=CoreDims: the toolkit's side carries its own core
    and one-layer-between terms (stray_capacitances()) and treats the core
    the way `core` treats the solver's; a matrix with no core net (a model
    solved without its core) is met with no core on the toolkit's side
    either. Without core_dims the toolkit's side is the adjacent plates
    alone, as in v7.9.0.

    v7.10.1: reference="floating" | "grounded" is what the reference does
    in the values seen from outside (reduce_layer_capacitance()), on both
    sides alike. unit_required=True refuses a file that states no unit
    instead of fitting one: the caller then asks for the unit. And
    source["origin"] is "expected" when the file is one this toolkit wrote
    (the comparison is then the estimate beside itself), "solve" otherwise;
    source["column"] is the heading that goes with it, "Q3D" or "expected".
    """
    source = read_capacitance_matrix(matrix_path, unit)
    fea = reduce_layer_capacitance(source["names"], source["C_pF"], d, plan, stack, core,
                                   reference)
    estimate = layer_capacitance_matrix(d, plan, stack, grid_mm, palmer, core=core_dims,
                                        pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                                        t_adh_um=t_adh_um, core_net=bool(fea["core"]))
    app = reduce_layer_capacitance(estimate["names"], estimate["C_pF"], d, plan, stack,
                                   core if core_dims is not None else "floating", reference)
    if source["unit_from"] == "assumed" and unit_required:
        theirs = sum(f["C_pF"] for f in fea["interfaces"])
        mine = sum(a["C_pF"] for a in app["interfaces"])
        raise ValueError(
            "%s does not state the unit of its values (no \"C Units:\" line). Choose the unit "
            "(\"Values in\" in the Studio, unit= in a call) and read the file again. Read as %s, "
            "its neighbouring layers total %.4g pF; the toolkit's estimate is %.4g pF."
            % (os.path.basename(str(matrix_path)), source["unit"], theirs, mine))
    if source["unit_from"] == "assumed":
        # No unit in the file. Units lie a thousand apart, so when the assumed one
        # puts the neighbouring layers more than ten times off this toolkit's
        # estimate, the unit that fits is taken instead, and reported as fitted.
        theirs = sum(f["C_pF"] for f in fea["interfaces"])
        mine = sum(a["C_pF"] for a in app["interfaces"])
        if theirs > 0 and mine > 0 and not 0.1 < theirs / mine < 10:
            was = _CAP_UNIT_PF[source["unit"].lower()]
            ratio = lambda u: theirs * _CAP_UNIT_PF[u.lower()] / was / mine
            best = min(("F", "mF", "uF", "nF", "pF", "fF", "aF"),
                       key=lambda u: abs(np.log(ratio(u))))
            if 0.1 < ratio(best) < 10:
                source = dict(read_capacitance_matrix(matrix_path, best), unit_from="fitted")
                fea = reduce_layer_capacitance(source["names"], source["C_pF"], d, plan,
                                               stack, core, reference)
    result = {"fea": fea, "app": app, "app_strays": estimate["strays"],
              "source": {"file": os.path.basename(str(matrix_path)), "unit": source["unit"],
                         "unit_from": source["unit_from"], "form": source["form"],
                         "nets": len(source["names"]), "origin": source["origin"],
                         "column": "expected" if source["origin"] == "expected" else "Q3D"}}
    result["report"] = layer_capacitance_report(result)
    return result


def layer_capacitance_report(result: dict) -> str:
    """The comparison of reduce_q3d_layer_matrix() as plain text."""
    fea, app, src = result["fea"], result["app"], result["source"]
    # v7.10.1: a file the toolkit wrote itself is not headed "Q3D"
    replay = src.get("origin") == "expected"
    col = src.get("column", "Q3D")
    floats = fea["reference"].get("treated_as", "floating") == "floating"

    def pct(a, b):
        if not b:
            return ""
        change = round(100.0 * (a / b - 1.0), 1)
        return "0.0 %" if change == 0 else "%+.1f %%" % change

    def pf(value):                       # three decimals, and no "-0.000"
        return "%10.3f" % (round(value, 3) + 0.0)

    L = ["Toolkit's own expected file reduced to the winding terminals" if replay
         else "Q3D layer matrix reduced to the winding terminals",
         "%s: %d nets, %s form, values in %s (%s)" % (
             src["file"], src["nets"], src["form"], src["unit"],
             {"file": "stated in the file", "argument": "as given",
              "assumed": "ASSUMED, the file does not state the unit",
              "fitted": "NOT STATED in the file, taken as the unit that fits the "
                        "toolkit's estimate"}[src["unit_from"]])]
    if replay:
        L += ["EXPECTED FILE, NOT A SOLVE: this toolkit wrote the file (it is headed %s)."
              % EXPECTED_FILE_MARK,
              "The column headed \"expected\" is the toolkit's estimate read back, so every",
              "difference below is the estimate against itself and shows nothing about the part."]
    if fea["core"]:
        L.append("Core: %s, %s." % (", ".join(fea["core"]["nets"]),
                                    "left floating" if fea["core"]["treated_as"] == "floating"
                                    else "made part of the reference"))
    L.append("Reference (%s): %s." % (
        ", ".join(fea["reference"]["nets"] + ["the solver's own"]),
        "left floating, no net charge on it" if floats else "grounded"))
    if fea["unchecked_names"]:
        L.append("Layers taken from the _L<number> ending alone; winding and turn come "
                 "from this design: %s." % ", ".join(fea["unchecked_names"]))
    L += ["", "Adjacent copper layers, pF",
          "  %-9s %-18s %10s %10s %9s" % ("layers", "turns", col, "toolkit", "")]
    for f, a in zip(fea["interfaces"], app["interfaces"]):
        L.append("  %-9s %-18s %s %s %9s" % (
            "L%d-L%d" % f["layers"],
            "%s T%d / %s T%d" % (f["pair"][0], f["turns"][0], f["pair"][1], f["turns"][1]),
            pf(f["C_pF"]), pf(a["C_pF"]), pct(f["C_pF"], a["C_pF"])))
    total_f = sum(f["C_pF"] for f in fea["interfaces"])
    total_a = sum(a["C_pF"] for a in app["interfaces"])
    L.append("  %-28s %s %s %9s" % ("sum", pf(total_f), pf(total_a), pct(total_f, total_a)))
    if result.get("app_strays"):
        # v7.9.1: the toolkit carries its own estimate of these terms
        def beside(label, q3d, mine):
            L.append("  %-44s %s %s %9s" % (label, pf(q3d), "" if mine is None else pf(mine),
                                            "" if mine is None else pct(q3d, mine)))
        L += ["", "Beside the adjacent plates, pF",
              "  %-44s %10s %10s %9s" % ("", col, "toolkit", "")]
        beside("layers that are not neighbours, total", fea["nonadjacent"]["total_pF"],
               app["nonadjacent"]["total_pF"])
        for (la, lb), c in fea["nonadjacent"]["largest"]:
            if abs(c) >= 0.0005:
                beside("    L%d-L%d" % (la, lb), c, app["nonadjacent"]["pairs_pF"].get((la, lb)))
        if fea["core"]:
            mine = app["core"]
            beside("layers to the core, total", fea["core"]["total_pF"],
                   mine["total_pF"] if mine else None)
            for no, c in sorted(fea["core"]["layers_pF"].items(), key=lambda item: -item[1])[:2]:
                beside("    L%d" % no, c, mine["layers_pF"].get(no) if mine else None)
        L.append("  %-44s %s" % ("layers to the reference, total (%s only)" % col,
                                 pf(fea["reference"]["total_pF"])))
    else:
        L += ["", "In the %s matrix and not in the toolkit's estimate, pF" % col,
              "  %-44s %s" % ("layers that are not neighbours, total",
                              pf(fea["nonadjacent"]["total_pF"]))]
        for (la, lb), c in fea["nonadjacent"]["largest"]:
            if abs(c) >= 0.0005:
                L.append("  %-44s %s" % ("    L%d-L%d" % (la, lb), pf(c)))
        if fea["core"]:
            faces = sorted(fea["core"]["layers_pF"].items(), key=lambda item: -item[1])[:2]
            L.append("  %-44s %s" % ("layers to the core, total", pf(fea["core"]["total_pF"])))
            for no, c in faces:
                L.append("  %-44s %s" % ("    L%d" % no, pf(c)))
        L.append("  %-44s %s" % ("layers to the reference, total",
                                 pf(fea["reference"]["total_pF"])))
    L += ["", "Capacitors between the winding terminals, pF",
          "the voltage rising around each turn, as the LTspice network is defined",
          "  %-12s %-18s %10s %10s %9s" % ("", "between", col, "toolkit", "")]
    for f, a in zip(fea["capacitors"], app["capacitors"]):
        L.append("  %-12s %-18s %s %s %9s" % (
            f["name"], "%s, %s" % f["nodes"], pf(f["pF"]), pf(a["pF"]), pct(f["pF"], a["pF"])))
    L += ["", "The same with every layer at its mean voltage, pF",
          "what the matrix alone supports: each layer is one potential in the solve",
          "  %-12s %-18s %10s %10s %9s" % ("", "between", col, "toolkit", "")]
    for f, a in zip(fea["capacitors"], app["capacitors"]):
        L.append("  %-12s %-18s %s %s %9s" % (
            f["name"], "%s, %s" % f["nodes"], pf(f["mean_pF"]), pf(a["mean_pF"]),
            pct(f["mean_pF"], a["mean_pF"])))
    L += ["", "Seen from outside, pF",
          ("the reference left floating: what two windings each hold to it couples them, "
           "in series" if floats else
           "the reference grounded: between windings what passes directly, as a guarded "
           "bridge reads it"),
          "  %-44s %10s %10s %9s" % ("", col, "toolkit", "")]
    for key, value in fea["seen"].items():
        label = ("primary to secondary barrier" if key == "barrier" else
                 "%s to %s, both shorted" % key if isinstance(key, tuple) else
                 "%s self, others shorted and floating" % key)
        L.append("  %-44s %s %s %9s" % (label, pf(value), pf(app["seen"][key]),
                                        pct(value, app["seen"][key])))
    if max(abs(v) for v in fea["to_reference_pF"].values()) >= 0.0005:
        L += ["", "Each terminal to the reference, pF (%s only)" % col]
        L += ["  %-44s %s" % (t, pf(v)) for t, v in fea["to_reference_pF"].items()]
    L += ["", "The charge that passes between windings is the same in both reductions.",
          "They differ in the energy held inside a winding, which the mean-voltage",
          "reduction leaves out."]
    return "\n".join(L)


def render_q3d_layer_fig(fig, result: dict) -> dict:
    """STANDARD DELIVERABLE: a Q3D layer matrix beside this toolkit's
    estimate. Left: capacitance of every adjacent copper pair, Q3D and
    toolkit. Right: the comparison of reduce_q3d_layer_matrix() as text.
    Returns `result` unchanged."""
    fea, app = result["fea"], result["app"]
    ax1, ax2 = fig.subplots(1, 2, width_ratios=[3, 2])
    xs = np.arange(len(fea["interfaces"]))
    col = result["source"].get("column", "Q3D")
    ax1.bar(xs - 0.2, [f["C_pF"] for f in fea["interfaces"]], width=0.4,
            color="#1F3864", label=col)
    ax1.bar(xs + 0.2, [a["C_pF"] for a in app["interfaces"]], width=0.4,
            color="#9DB7D8", label="toolkit")
    ax1.set_xticks(xs)
    ax1.set_xticklabels(["L%d-L%d\n%s-%s" % (*f["layers"], *f["pair"])
                         for f in fea["interfaces"]], fontsize=7)
    ax1.set_ylabel("C (pF)")
    ax1.set_title("adjacent copper layers: %s beside the toolkit estimate"
                  % ("the toolkit's own expected file" if col != "Q3D" else col), fontsize=10)
    ax1.grid(True, axis="y", lw=0.3, alpha=0.4)
    if len(xs):
        ax1.legend(fontsize=8)
    ax2.axis("off")
    heading, _, body = result["report"].partition("\n")     # the heading is the title
    ax2.text(0.0, 0.99, body, va="top", ha="left", fontsize=6.5,
             family="monospace", transform=ax2.transAxes)
    fig.suptitle(heading, fontsize=10)
    return result


def write_q3d_expected_layer_matrix(txt_path: str, d: Derived,
                                    plan: WindingPlan, stack: Stackup,
                                    core: CoreDims = None,
                                    pcb_bottom_clearance_mm: float = None,
                                    core_net: bool = True,
                                    t_adh_um: float = 0.0) -> str:
    """The toolkit's estimate of the one-net-per-layer capacitance matrix
    in the layout of a Q3D matrix export, so the two compare cell by cell
    and read_capacitance_matrix() reads either. Written beside the script
    by export_q3d_script(layers_as_nets=True). v7.9.1: with core the
    estimate carries the layers with one layer between them and one CORE
    net (the solve may split the core in two; their sum compares);
    core_net=False is for a model built without its core."""
    estimate = layer_capacitance_matrix(d, plan, stack, core=core,
                                        pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                                        t_adh_um=t_adh_um, core_net=core_net)
    names, C = estimate["names"], estimate["C_pF"]
    net = reduce_layer_capacitance(names, C, d, plan, stack)
    if estimate["core_net"]:
        scope = ["Adjacent copper layers, layers with one layer between them, and every layer",
                 "to the core (one net, CORE, floating in the reduction below). Nothing to ground."]
    elif estimate["strays"]:
        scope = ["Adjacent copper layers and layers with one layer between them. No core in",
                 "this model, and nothing to ground."]
    else:
        scope = ["Adjacent copper layers only: this estimate has no coupling between layers",
                 "that are not neighbours, none to the core and none to ground."]
    L = ["ANALYTIC EXPECTATION IN Q3D MATRIX FORMAT, ONE NET PER COPPER LAYER",
         "planar_magnetics_toolkit v%s | %d layers, %s, %g mm dielectric (er=%g)"
         % (__version__, len(stack.layer_windings), stack.cu_weight,
            stack.dielectric_mm, stack.er),
         *scope,
         "Problem Type:C",
         "C Units:pF",
         "",
         "Capacitance Matrix",
         "\t" + "\t".join(names)]
    L += [nm + "\t" + "\t".join("%.9g" % (v + 0.0) for v in row) for nm, row in zip(names, C)]
    L += ["", "Capacitors between the winding terminals that this matrix reduces to (pF)"]
    L += ["  %-12s %-18s %12.4f" % (c["name"], "%s, %s" % c["nodes"], c["pF"])
          for c in net["capacitors"]]
    with open(txt_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    return txt_path


def render_cap_fig(fig, d: Derived, plan: WindingPlan, stack: Stackup,
                   f_hz: float = None, grid_mm: float = 0.05,
                   core: CoreDims = None,
                   pcb_bottom_clearance_mm: float = None,
                   t_adh_um: float = 0.0) -> dict:
    """STANDARD DELIVERABLE: capacitance report.

    Left: per-interface plate capacitances (bars, colored by inter/intra).
    Right: summary text - C_iso, per-winding self-C with floating
    potentials, dielectric data and loss resistances at f_hz.
    v7.9.1: with core the values include the layers with one layer between
    them and the path through the floating core (winding_capacitances()).
    """
    res = winding_capacitances(d, plan, stack, f_hz, grid_mm, core=core,
                               pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                               t_adh_um=t_adh_um)
    ax1, ax2 = fig.subplots(1, 2, width_ratios=[3, 2])
    ifaces = res["interfaces"]
    xs = np.arange(len(ifaces))
    cols = ["#b03030" if i["kind"] == "inter" else "#3060b0"
            for i in ifaces]
    bars = ax1.bar(xs, [i["C_pF"] for i in ifaces], color=cols)
    # v7.1.4: numeric value on every bar, plus turn numbers and the
    # TRUE separation in the label (blank-widened interfaces differ
    # from the stack dielectric) - previously only bar heights were
    # shown and the per-interface numbers were unreadable.
    tmap = stack.turns_map(plan)
    ymax = max((i["C_pF"] for i in ifaces), default=1.0)
    for b, i in zip(bars, ifaces):
        ax1.text(b.get_x() + b.get_width() / 2,
                 b.get_height() + 0.015 * ymax,
                 "%.1f" % i["C_pF"], ha="center", va="bottom",
                 fontsize=7)
    labels = []
    for i in ifaces:
        la, lb = i["layers"]
        ta, tb = tmap[la - 1], tmap[lb - 1]
        lbl = "L%d-L%d\n%s-%s" % (la, lb, *i["pair"])
        if ta is not None and tb is not None:
            lbl += "\nT%d-T%d" % (ta, tb)
        s_mm = i.get("s_mm", stack.dielectric_mm)
        if abs(s_mm - stack.dielectric_mm) > 1e-9:
            lbl += "\ns=%.3f" % s_mm
        labels.append(lbl)
    ax1.set_xticks(xs)
    ax1.set_xticklabels(labels, fontsize=7)
    ax1.set_ylim(0, ymax * 1.12)
    ax1.set_ylabel("C (pF)")
    ax1.set_title("adjacent-interface plate capacitances\n(red = "
                  "inter-winding, blue = intra-winding)", fontsize=10)
    ax1.grid(True, axis="y", lw=0.3, alpha=0.4)

    lines = ["dielectric: er = %.2f, tan_d = %.4f, s = %g mm"
             % (res["er"], res["tan_d"], stack.dielectric_mm)]
    n_blank = sum(1 for nm in stack.layer_windings if nm == BLANK_LAYER)
    if n_blank:
        lines.append("%d blank layer(s): interfaces across them use "
                     "their true separation" % n_blank)
    lines.append("")
    if not plan.of_role("secondary"):
        lines += ["No secondary winding. Isolation-barrier capacitance is undefined."]
    else:
        lines += ["C_iso (windings shorted, P group vs S group):",
                  "    %.1f pF" % res["C_iso_pF"]]
        if "R_p_iso_ohm" in res:
            lines.append("    R_p = %.1f kohm at %.0f kHz"
                         % (res["R_p_iso_ohm"] / 1e3, f_hz / 1e3))
    lines.append("")
    for name, r in res["self"].items():
        lines.append("%s self-C (others floating): %.1f pF"
                     % (name, r["C_self_pF"]))
        if "R_p_ohm" in r:
            lines.append("    R_p = %.1f kohm" % (r["R_p_ohm"] / 1e3))
        for fn, uv in r["floating_potentials"].items():
            lines.append("    %s floats to %.3f of drive%s"
                         % (fn, uv, " (adjacent plates)" if res["strays"] else ""))
    lines += ["", "Adjacent copper interfaces, rasterized overlap areas,",
              "Palmer fringing and a linear along-turn potential model."]
    strays, plates = res["strays"], res["plates_only"]
    if strays:
        lines += ["", "Beside the adjacent plates (v7.9.1):",
                  "  layers with one layer between them: %d pairs, %.2f pF in all"
                  % (len(strays["skip"]), strays["skip_total_pF"]),
                  "  every layer to the core, which floats: %.2f pF in all"
                  % strays["core_total_pF"]]
        if strays["face_pF"]:
            lines.append("    outer layers face the plates across %.2f / %.2f mm: %s pF"
                         % (strays["gap_top_mm"], strays["gap_bottom_mm"],
                            " / ".join("%.2f" % v for v in strays["face_pF"].values())))
            buried = (strays.get("buried_top_mm") or 0.0, strays.get("buried_bottom_mm") or 0.0)
            if max(buried) > 0:
                # v7.10.1: blank outer layers are board in series with the air, not air
                lines.append("    of which %.3f / %.3f mm is blank board (er %.2f), in series with the air"
                             % (*buried, res["er"]))
        lines.append("    each layer's edges to the post and legs: %.2f pF" % strays["edge_pF"])
        lines.append("Adjacent plates alone would give:")
        if plan.of_role("secondary"):
            lines.append("    C_iso %.1f pF" % plates["C_iso_pF"])
        for name, value in plates["self"].items():
            lines.append("    %s self-C %.1f pF" % (name, value))
        lines.append("The two stray factors are set from Q3D runs on ER23 boards.")
        if f_hz and res["tan_d"] > 0:
            # v7.10.1: the loss tangent is the board's
            lines.append("R_p counts the part of each capacitance that lies in the board")
            lines.append("(tan_d is the board's; the path through the core runs through air).")
    else:
        lines.append("Core capacitance is excluded.")
    ax2.axis("off")
    ax2.text(0.02, 0.98, "\n".join(lines), va="top", ha="left",
             fontsize=9, family="monospace", transform=ax2.transAxes)
    fig.suptitle("Winding capacitances - compare against Maxwell "
                 "electrostatic solve / LCR measurement", fontsize=10)
    return res


# ------------------------------------------------------------------------------
# 12. LEAKAGE INDUCTANCE, MAGNETIZING INDUCTANCE, COUPLING COEFFICIENT
# ------------------------------------------------------------------------------


# Core material grades selectable per core shape. Sources:
#   - Ferroxcube ER23/3.6/13 datasheet (2008): ungapped 3F35 core set
#     A_L = 2600 nH +/-25%, mu_e ~ 1180.
#   - Ferroxcube 3F35 / 3F36 material specifications (mu_i, B, Pv).
# Legacy 3F35 is from the older Ferroxcube handbook; the 2020-02-28
# ER23/3.6/13 set specification gives 2500 nH for 3F36. Its equivalent
# permeability is about 1050 using the set's effective dimensions.
CORE_MATERIALS = {
    "ER23/3.6/13": {
        "3F35": {"mu_i": 1400, "A_L0_nH": 2600.0, "A_L0_tol_pct": 25,
                 "mu_e": 1180, "A_L0_source": "datasheet",
                 "B_mT_25C": 500, "B_mT_100C": 420, "rho_ohm_m": 10.0,
                 "f_range": "0.5-1 MHz",
                 # ER23 core-set MAX losses (<=) at 100 C / 500 kHz,
                 # converted to kW/m3 with Ve = 1340 mm3 -> conservative
                 "loss_pts_100C": [(500e3, 50.0, 119.4),
                                   (500e3, 100.0, 895.5)],
                 "loss_source": "ER23 core-set max (conservative)"},
        "3F36": {"mu_i": 1600, "A_L0_nH": 2500.0, "A_L0_tol_pct": 25,
                 "mu_e": 1050, "A_L0_source": "ER23 set specification (2020)",
                 "B_mT_25C": 520, "B_mT_100C": 420,
                 "f_range": "0.5-1 MHz",
                 # material spec TYPICAL Pv at 100 C / 500 kHz
                 "loss_pts_100C": [(500e3, 50.0, 90.0),
                                   (500e3, 100.0, 700.0)],
                 "loss_source": "3F36 material spec typ",
                 "rho_ohm_m": 12.0},   # DC resistivity, 3F36 material spec
    },
}


def validate_center_gap(core: CoreDims, gap_mm: float) -> None:
    """The total removed pole-tip length must leave positive nominal ferrite."""
    if not np.isfinite(gap_mm) or not 0 <= gap_mm < core.window_total_nom:
        raise ValueError(f"Center-post gap must be finite and at least zero, and smaller "
                         f"than the {core.window_total_nom:g} mm nominal post height.")


def assembly_A_L_nH(mu_i: float, core: CoreDims, gap_mm: float = 0.0,
                    t_adh_um: float = 0.0) -> float:
    """A_L (nH) of the assembled core set from the series reluctance
    chain - the v6.8 model that makes the adhesive bondline a physical
    input instead of a post-hoc explanation:

        A_L = mu0 / (  l_e/(mu_i*A_e)                 core path
                     + (g + t_adh)/A_center_post      ground gap + glue
                     +  t_adh     /A_outer_legs  )    glue only

    The bondline separates the halves EVERYWHERE (one joint per
    assembly), so the legs see t_adh and the recessed center post sees
    g + t_adh - per the assembly practice where the adhesive fills the
    ground center gap too. Fringing, nonlinear permeability and tolerances
    are omitted. Zero gap and zero bondline represent perfect mating.
    This geometry-based result may differ from a catalog set value.
    """
    if not np.isfinite(mu_i) or mu_i <= 0:
        raise ValueError("relative permeability must be finite and positive")
    validate_center_gap(core, gap_mm)
    if not np.isfinite(t_adh_um) or t_adh_um < 0:
        raise ValueError("bondline must be finite and nonnegative")
    g_m = gap_mm * 1e-3
    t_m = t_adh_um * 1e-6
    R = (core.l_e_mm * 1e-3 / (mu_i * core.A_e_mm2 * 1e-6)
         + (g_m + t_m) / (core.center_post_area_mm2 * 1e-6)
         + t_m / (core.outer_legs_area_mm2 * 1e-6))
    return MU0 / R * 1e9


def _catalog_number(value, field, *, positive=True):
    if (type(value) not in (int, float) or not np.isfinite(value)
            or (positive and value <= 0)):
        kind = "positive finite" if positive else "finite"
        raise ValueError(f"{field} must be a {kind} number")
    return value


def _catalog_records(path, field):
    import json
    with open(path, encoding="utf-8-sig") as source:
        doc = json.load(source)
    if (not isinstance(doc, dict)
            or doc.get("schema") != "planar_magnetics_" + field
            or doc.get("schema_version", 1) != 1
            or not isinstance(doc.get(field), list)):
        raise ValueError(f"{path}: expected a version 1 {field} catalog")
    if field == "cores" and "units" in doc:
        units = doc["units"]
        expected = {"length": "mm", "area": "mm2", "volume": "mm3"}
        if not isinstance(units, dict) or any(units.get(k) != v for k, v in expected.items()):
            raise ValueError(f"{path}: core dimensions must use mm, mm2 and mm3")
    seen = set()
    for record in doc[field]:
        name = record.get("name") if isinstance(record, dict) else None
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{path}: missing {field} record name")
        if name.startswith("_"):
            continue
        if name in seen:
            raise ValueError(f"{path}: duplicate record {name!r}")
        seen.add(name)
        yield name, record


def core_from_json(entry: dict) -> CoreDims:
    """CoreDims from one entry of the planar_magnetics_cores.json
    library (nom + explicit mmc; tolerances never re-derived)."""
    fp, h = entry["footprint"], entry["height"]
    asm = entry["assembly"]
    ep = entry["effective_parameters"]
    if asm["type"] not in ("ER+ER", "ER+I", "EQ+EQ", "EQ+I"):
        raise ValueError(f"unsupported assembly type {asm['type']!r}")
    height_fields = ["half_height", "window_recess"]
    if asm["type"].endswith("+I"):
        height_fields.append("plate_height")
    for table, keys in ((fp, ("bd", "din", "dout", "a")), (h, height_fields)):
        for key in keys:
            nom = _catalog_number(table[key]["nom"], key + ".nom")
            mmc = _catalog_number(table[key]["mmc"], key + ".mmc")
            largest = key in ("bd", "din", "a")
            if (largest and mmc < nom) or (not largest and mmc > nom):
                raise ValueError(f"{key}: MMC is on the wrong side of nominal")
    if fp["din"]["mmc"] >= fp["dout"]["mmc"]:
        raise ValueError("center post fills or exceeds the winding window")
    if not fp["bd"]["mmc"] < fp["dout"]["mmc"] < fp["a"]["mmc"]:
        raise ValueError("ER/EQ footprint requires depth < window diameter < width at MMC")
    if h["window_recess"]["nom"] >= h["half_height"]["nom"]:
        raise ValueError("window recess leaves no core back plate")
    for key in ("center_post_area_mm2", "outer_legs_area_mm2"):
        _catalog_number(asm[key], key)
    for key in ("A_e_mm2", "l_e_mm", "V_e_mm3"):
        _catalog_number(ep[key], key)
    a_min = ep.get("A_min_mm2")              # optional: older catalogs omit it
    if a_min is not None:
        _catalog_number(a_min, "A_min_mm2")
    for grade, model in entry["materials"].items():
        _catalog_number(model["A_L_nH"], f"{grade} catalog A_L")
    # v7.6 plan-view leg detail. Optional, so a v7.5 catalog still loads:
    # without it the leg is the earlier sharp one whose arc runs to the edge.
    opening = fp.get("c") or {}
    c_nom, c_mmc = opening.get("nom"), opening.get("mmc")
    if (c_nom is None) != (c_mmc is None):
        raise ValueError("c: give both nom and mmc, or neither")
    if c_nom is not None:
        _catalog_number(c_nom, "c.nom")
        _catalog_number(c_mmc, "c.mmc")
        if c_mmc > c_nom:
            raise ValueError("c: MMC is on the wrong side of nominal")
        if not fp["din"]["mmc"] < c_mmc < fp["dout"]["mmc"]:
            raise ValueError("leg opening must lie between the post and window diameters")
    radii = fp.get("corner_radius") or {}
    corner = {}
    for key in ("outer", "tip"):
        value = radii.get(key)
        corner[key] = 0.0 if value is None else _catalog_number(
            value, f"corner_radius.{key}", positive=False)
        if corner[key] < 0 or corner[key] >= fp["bd"]["nom"] / 2:
            raise ValueError(f"corner_radius.{key} must be at least zero and less than half the depth")
    recommended = (fp.get("recommended_cutout") or {}).get("corner_radius_max")
    if recommended is not None:
        _catalog_number(recommended, "recommended_cutout.corner_radius_max", positive=False)
        if recommended < 0:
            raise ValueError("recommended_cutout.corner_radius_max must be at least zero")
    bases = [str(part.get("basis") or "") for part in (opening, radii) if part]
    if not bases:
        basis = "not in the catalog"
    elif any(b.startswith("assumed") for b in bases):
        basis = "assumed"
    elif any(b.startswith("same") for b in bases):
        basis = "same shape, other maker"
    else:
        basis = "datasheet"
    kw = dict(
        name=entry["name"],
        c_nom=c_nom, c_mmc=c_mmc, r_outer=corner["outer"], r_tip=corner["tip"],
        cutout_radius_rec=recommended, geometry_basis=basis,
        manufacturer=entry.get("manufacturer") or entry.get("vendor") or "",
        bd_nom=fp["bd"]["nom"], bd_mmc=fp["bd"]["mmc"], bd_tol=0.0,
        din_nom=fp["din"]["nom"], din_mmc=fp["din"]["mmc"], din_tol=0.0,
        dout_nom=fp["dout"]["nom"], dout_mmc=fp["dout"]["mmc"],
        dout_tol=0.0,
        a_nom=fp["a"]["nom"], a_mmc=fp["a"]["mmc"], a_tol=0.0,
        half_h_nom=h["half_height"]["nom"],
        half_h_tol=round(h["half_height"]["nom"]
                         - h["half_height"]["mmc"], 6),
        window_nom=h["window_recess"]["nom"],
        window_mmc=h["window_recess"]["mmc"], window_tol=0.0,
        A_e_mm2=ep["A_e_mm2"], l_e_mm=ep["l_e_mm"],
        V_e_mm3=ep.get("V_e_mm3", 0.0),
        A_min_mm2=a_min,
        assembly_type=asm["type"],
        center_post_area_mm2=asm["center_post_area_mm2"],
        outer_legs_area_mm2=asm["outer_legs_area_mm2"],
    )
    if "plate_height" in h:
        kw["plate_h_nom"] = h["plate_height"]["nom"]
        kw["plate_h_min"] = h["plate_height"]["mmc"]
    return CoreDims(**kw)


def load_core_library(path: str) -> dict:
    """{display name: json entry} from planar_magnetics_cores.json,
    template entries excluded. Raises with a clear message on schema
    mismatch so the GUI can show it verbatim."""
    out = {}
    for name, entry in _catalog_records(path, "cores"):
        try:
            core_from_json(entry)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ValueError(f"{path}, core {name}: {exc}") from exc
        out[name] = entry
    if not out:
        raise ValueError("%s: no usable core entries" % path)
    return out


def load_material_library(path: str) -> dict:
    """{model name: entry} from planar_magnetics_materials.json.
    Entries with mu_i null are stubs awaiting datasheet values and are
    skipped (they cannot drive the A_L chain)."""
    out = {}
    for name, entry in _catalog_records(path, "materials"):
        try:
            mu = entry["mu_i"]["value"]
            if mu is None:
                continue
            _catalog_number(mu, "mu_i")
            if not isinstance(entry["base_material"], str) or not entry["base_material"].strip():
                raise ValueError("missing base material grade")
            tol = entry["mu_i"].get("tol_pct")
            if tol is not None and not 0 <= _catalog_number(tol, "mu_i tolerance", positive=False) < 100:
                raise ValueError("mu_i tolerance must be in [0, 100)%")
            for field in ("density_kg_m3", "bulk_conductivity_S_m"):
                if entry.get(field) is not None:
                    value = _catalog_number(entry[field], field, positive=field == "density_kg_m3")
                    if value < 0:
                        raise ValueError(f"{field} must be nonnegative")
            for key, value in (entry.get("B_sat_mT") or {}).items():
                if re.fullmatch(r"-?\d+C", key) and value is not None:
                    _catalog_number(value, "B_sat_mT." + key)
            cl = entry.get("core_loss") or {}
            if cl.get("model") == "ferroxcube_piecewise":
                if not cl.get("bands"):
                    raise ValueError("piecewise core loss needs frequency bands")
                previous_end = 0
                for band in cl["bands"]:
                    for key in ("f_min_Hz", "f_max_Hz", "Cm", "x", "y"):
                        _catalog_number(band[key], key)
                    if not previous_end <= band["f_min_Hz"] < band["f_max_Hz"]:
                        raise ValueError("loss frequency bands must be ordered and non-overlapping")
                    previous_end = band["f_max_Hz"]
                    for key in ("Ct2", "Ct1", "Ct"):
                        _catalog_number(band[key], key, positive=False)
                if cl.get("T_valid_C") is not None:
                    low, high = cl["T_valid_C"]
                    if _catalog_number(low, "minimum temperature", positive=False) >= _catalog_number(
                            high, "maximum temperature", positive=False):
                        raise ValueError("loss temperature range must increase")
            elif cl.get("modeled"):
                for key in ("Cm", "x", "y"):
                    _catalog_number(cl[key], key)
            for point in entry.get("loss_reference_points") or ():
                for key in ("f_kHz", "B_mT", "Pv_kW_m3"):
                    _catalog_number(point[key], key)
                _catalog_number(point["T_C"], "T_C", positive=False)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ValueError(f"{path}, material {name}: {exc}") from exc
        out[name] = entry
    if not out:
        raise ValueError(f"{path}: no populated material models")
    return out


def material_models_for(core_entry: dict, matlib: dict) -> list:
    """Material MODEL names offered for one core set: every model whose
    base_material appears in the set's vendor materials object."""
    grades = set((core_entry.get("materials") or {}).keys())
    return [n for n, e in matlib.items()
            if e.get("base_material") in grades]


def mat_adapter(core_entry: dict, mat_entry: dict) -> dict:
    """Adapt a JSON (core set, material model) pair to the legacy `mat`
    dict consumed by the figures and exports. Marks A_L_model so those
    call sites switch to the mu_i reluctance chain; catalog A_L rides
    along for comparison."""
    grade = mat_entry["base_material"]
    cat = (core_entry.get("materials") or {}).get(grade, {})
    bs = mat_entry.get("B_sat_mT") or {}
    fr = mat_entry.get("f_range_kHz") or {}
    return {
        "A_L_model": "mu_i_chain",
        "mu_i": mat_entry["mu_i"]["value"],
        "mu_i_tol_pct": mat_entry["mu_i"].get("tol_pct"),
        "A_L0_nH": cat.get("A_L_nH"),          # catalog, for comparison
        "A_L0_tol_pct": cat.get("tol_pct"),
        "A_L0_source": "vendor catalog (set table)",
        "B_mT_25C": bs.get("25C"), "B_mT_100C": bs.get("100C"),
        "B_reference_mT": {int(key[:-1]): value for key, value in bs.items()
                           if re.fullmatch(r"-?\d+C", key) and value is not None},
        "f_range": ("%s-%s kHz" % (fr.get("min", "?"), fr.get("max", "?"))
                    if fr else "n/a"),
        "core_loss": mat_entry.get("core_loss"),
        "loss_reference_points": mat_entry.get("loss_reference_points"),
        "bulk_conductivity_S_m": mat_entry.get("bulk_conductivity_S_m"),
        "density_kg_m3": mat_entry.get("density_kg_m3"),
        "model_name": mat_entry["name"],
    }


def catalog_A_L_nH(mat: dict):
    """The vendor's ungapped A_L for this core set and material, or None
    when the catalog has none (or only an estimate)."""
    value = mat.get("A_L0_nH")
    if not value or mat.get("A_L0_source") == "estimated":
        return None
    return float(value)


def resolve_A_L_nH(mat: dict, core: CoreDims, gap_mm: float = 0.0,
                   t_adh_um: float = 0.0, mating: str = "catalog") -> float:
    """One place that decides how A_L is computed.

    JSON-era material models (mat["A_L_model"] == "mu_i_chain") use the
    full assembly reluctance chain - mu_i core path + (g + t_adh) at
    the center post + t_adh at the outer legs. Legacy CORE_MATERIALS
    dicts keep the exact v6.x behavior (catalog A_L0 + center gap),
    with t_adh folded in as extra interface reluctance so the knob
    still works there.

    v7.9.1, mating="catalog" (default): the chain result is not allowed
    above the vendor's ungapped A_L for the set. With no gap and no
    bondline the chain describes two halves mated without any interface,
    1.5 to 2.2 times the catalog value on the listed sets; a real lapped
    joint has the reluctance the catalog value implies. A gap or bondline
    whose reluctance exceeds that joint takes over, so gapped results are
    the chain's, unchanged. mating="ideal" returns the chain alone: what a
    field model with the faces touching solves, and what the solver
    sidecars compare against.
    """
    validate_center_gap(core, gap_mm)
    if not np.isfinite(t_adh_um) or t_adh_um < 0:
        raise ValueError("bondline must be finite and nonnegative")
    if mating not in ("catalog", "ideal"):
        raise ValueError("mating must be 'catalog' or 'ideal'")
    if mat.get("A_L_model") == "mu_i_chain":
        chain = assembly_A_L_nH(mat["mu_i"], core, gap_mm, t_adh_um)
        catalog = catalog_A_L_nH(mat) if mating == "catalog" else None
        return chain if catalog is None else min(chain, catalog)
    A_L = mat["A_L0_nH"]
    if gap_mm > 0:
        A_L = gapped_A_L_nH(A_L, gap_mm, core.A_e_mm2)
    if t_adh_um > 0:
        t_m = t_adh_um * 1e-6
        inv = 1e9 / A_L + t_m / (MU0 * core.center_post_area_mm2 * 1e-6) \
            + t_m / (MU0 * core.outer_legs_area_mm2 * 1e-6)
        A_L = 1e9 / inv
    return A_L


def inductance_tolerance(mat: dict, core: CoreDims, turns: float, gap_mm: float = 0.0,
                         t_adh_um: float = 0.0):
    """The inductance of `turns` over the tolerance of the core set (v7.10.1).

    The tolerance is the catalog's for the mated set (A_L +/-25 % on the
    ER23/3.6/13 in 3F36) when the catalog gives one, and the material's
    mu_i tolerance only when it does not: a finished set is specified as a
    set, joint included, and the two differ on eleven of the 29 listed
    core and material pairs. Up to v7.10.0 the material's came first, and
    three turns on that set read 18 to 27 uH where the set allows 16.875
    to 28.125.

    The set is varied as a set: mu_i and the catalog A_L together, through
    resolve_A_L_nH(). Without a gap that is the tolerance itself. With one
    the gap's own reluctance does not vary, so the band narrows as the gap
    grows, and it does so from the ungapped band onward (varying mu_i
    alone under the nominal catalog value gave no band at all at a gap of
    1 um). Gap and bondline tolerances are not in the band.

    Returns None without a tolerance, else {"basis": "set" | "material",
    "tol": as listed, "minus_pct", "plus_pct", "L_H", "L_low_H",
    "L_high_H"}.
    """
    tol, basis = mat.get("A_L0_tol_pct"), "set"
    if tol is None or catalog_A_L_nH(mat) is None:
        tol, basis = mat.get("mu_i_tol_pct"), "material"
    if tol is None:
        return None
    if isinstance(tol, str):             # asymmetric, e.g. "+30/-20"
        try:
            up, dn = (abs(float(x)) for x in tol.replace("+", "").split("/"))
        except ValueError:
            return None
    else:
        up = dn = float(tol)
    if not (up or dn) or dn >= 100:
        return None

    def at(scale):
        varied = dict(mat)
        for key in ("mu_i", "A_L0_nH"):
            if mat.get(key):
                varied[key] = mat[key] * scale
        return turns ** 2 * resolve_A_L_nH(varied, core, gap_mm, t_adh_um) * 1e-9

    return {"basis": basis, "tol": tol, "minus_pct": dn, "plus_pct": up, "L_H": at(1.0),
            "L_low_H": at(1.0 - dn / 100.0), "L_high_H": at(1.0 + up / 100.0)}


def gapped_A_L_nH(A_L0_nH: float, gap_mm: float,
                  A_e_mm2: float = 50.2) -> float:
    """A_L with a CENTER-POST gap g (outer legs still mate).

    Adds the gap reluctance to the measured ungapped reluctance:
        1/A_L(g) = 1/A_L0 + g / (mu0 * A_e)
    Fringing is neglected, which UNDERESTIMATES the gapped A_L by ~10%
    (check: 3F35 A250 part, gap ~ 260 um -> model 222 nH vs datasheet
    250 nH). Good enough for pre-Maxwell estimates; Maxwell resolves it.
    """
    if not np.isfinite([A_L0_nH, gap_mm, A_e_mm2]).all() or min(A_L0_nH, A_e_mm2) <= 0 or gap_mm < 0:
        raise ValueError("A_L and area must be finite and positive, and gap nonnegative")
    inv = 1.0 / A_L0_nH + (gap_mm * 1e-3) / (MU0 * A_e_mm2 * 1e-6) * 1e-9
    return 1.0 / inv


def leakage_inductance(d: Derived, plan: WindingPlan, stack: Stackup,
                       winding_currents: dict = None,
                       b_w: float = None, reference_winding: str = None) -> dict:
    """Total leakage inductance referred to the primary, energy method.

    PURE GEOMETRY (mu0 paths only - no core properties involved): the
    leakage field in the window is H(z) = F(z)/b_w, and
        W = 1/2 * mu0 * (MLT / b_w) * integral(F(z)^2 dz),  L_lk = 2W/Ip^2.
    F(z) is the MMF staircase already used by the Dowell model: constant
    through each dielectric gap, linear through each copper layer (the
    layer integral is t*(F0^2 + F0*Fh + Fh^2)/3).

    b_w defaults to the copper track width (r_out - r_in); the physical
    window breadth is slightly larger, so treat the choice as a ~20%
    modeling band and let Maxwell arbitrate.
    For signed or complex RMS currents, normalize the energy by the
    squared magnitude of the selected current. Defaults to the first primary.
    Returns L in henries plus the pieces (MLT, integral) for inspection.
    """
    if b_w is None:
        b_w = d.r_out_win - d.r_in_win
    t = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0
    sgap = stack.dielectric_mm
    if not np.isfinite(b_w) or b_w <= 0:
        raise ValueError("window breadth must be finite and positive")
    cur = default_winding_currents(plan) if winding_currents is None else winding_currents
    reference = reference_winding or next(w.name for w in plan.windings if w.role == "primary")
    if reference not in cur or not np.isfinite(cur[reference]) or cur[reference] == 0:
        raise ValueError("leakage referral needs a winding with nonzero finite current")
    prof = layer_mmf_profile(plan, stack, cur)
    integ = 0.0                                  # integral F^2 dz, mm
    for i, pl in enumerate(prof):
        f0, fh = pl["F0"], pl["Fh"]
        integ += t * (abs(f0)**2 + (f0.conjugate() * fh).real + abs(fh)**2) / 3.0
        if i < len(prof) - 1:                    # gap above this layer
            integ += sgap * abs(fh)**2
    mlt = np.pi * (d.r_in_win + d.r_out_win)     # 2*pi*r_mean, mm
    L = MU0 * (mlt / b_w) * (integ * 1e-3) / abs(cur[reference]) ** 2
    balanced = abs(prof[-1]["Fh"]) < 1e-9
    return {"L_lk_H": L, "integral_F2_dz_mm": integ, "MLT_mm": mlt,
            "b_w_mm": b_w, "mmf_balanced": balanced,
            "note": (None if balanced else
                     "net ampere-turns != 0: the window integral now also "
                     "contains magnetizing energy - NOT pure leakage")}


def magnetizing_inductance(plan: WindingPlan, A_L_nH: float = None,
                           mu_e: float = None, A_e_mm2: float = None,
                           l_e_mm: float = None) -> dict:
    """Magnetizing inductance - THIS is where the core properties enter.

    Give either A_L_nH (nH per turn^2, ungapped from the datasheet) or the
    triple (mu_e, A_e_mm2, l_e_mm) -> A_L = mu0 * mu_e * A_e / l_e.
    VERIFY A_e / l_e / mu_e against the actual core datasheet and material
    grade - they are inputs here, not built-in constants.
    Returns per-winding magnetizing inductance N^2 * A_L.
    """
    if A_L_nH is None:
        if None in (mu_e, A_e_mm2, l_e_mm):
            raise ValueError("give A_L_nH, or all of mu_e, A_e_mm2, l_e_mm")
        if not np.isfinite([mu_e, A_e_mm2, l_e_mm]).all() or min(mu_e, A_e_mm2, l_e_mm) <= 0:
            raise ValueError("permeability, core area and path length must be finite and positive")
        A_L_nH = MU0 * mu_e * (A_e_mm2 * 1e-6) / (l_e_mm * 1e-3) * 1e9
    if not np.isfinite(A_L_nH) or A_L_nH <= 0:
        raise ValueError("A_L must be finite and positive")
    out = {"A_L_nH": A_L_nH, "windings": {}}
    for w in plan.windings:
        out["windings"][w.name] = w.turns ** 2 * A_L_nH * 1e-9   # H
    return out


def pairwise_leakage(d: Derived, plan: WindingPlan, stack: Stackup,
                     b_w: float = None) -> dict:
    """Two-winding leakage for EVERY pair, each referred to the first
    winding of the pair.

    Pair (i, j) is driven in opposition with the rest of the stack open:
    per-turn currents +1 in i, -Ni/Nj in j, 0 elsewhere. That is the
    balanced ampere-turn condition of the pair. A terminal short gives a
    different current ratio at finite magnetizing L. With one primary and one
    secondary this is exactly the v6.3 leakage_inductance() call.

    Returns {"names", "L_lk_H": {(i,j): H}, "profiles": {(i,j): prof}}.
    """
    names = [w.name for w in plan.windings]
    turns = {w.name: w.turns for w in plan.windings}
    out, profs = {}, {}
    for a in range(len(names)):
        for b in range(a + 1, len(names)):
            ni, nj = names[a], names[b]
            cur = {n: 0.0 for n in names}
            cur[ni] = 1.0
            cur[nj] = -turns[ni] / turns[nj]
            lk = leakage_inductance(d, plan, stack, cur, b_w, reference_winding=ni)
            out[(ni, nj)] = lk["L_lk_H"]
            profs[(ni, nj)] = lk
    return {"names": names, "L_lk_H": out, "profiles": profs}


def leakage_matrix(d: Derived, plan: WindingPlan, stack: Stackup,
                   b_w: float = None, above=None) -> dict:
    """Window-field energy as a matrix in the winding currents (v7.9.1).

    The window field is linear in the winding currents, F(z) = sum of
    I_i * f_i(z) with f_i the MMF staircase of winding i alone, so the
    energy leakage_inductance() integrates is the quadratic form

        W = 1/2 * I' G I,   G_ij = mu0 * (MLT / b_w) * integral(f_i f_j dz)

    over the copper (linear through each sheet) and the dielectric between
    sheets. G is a Gram matrix: symmetric, and W > 0 for any nonzero
    currents. For a pair driven in opposition, I_i = 1 and I_j = -N_i/N_j,
    I' G I is exactly pairwise_leakage()'s value, and the same holds for
    every other set of currents whose ampere-turns sum to zero: nothing is
    fitted, so nothing is lost when there are more winding pairs than
    windings.

    Currents that do not sum to zero leave a net MMF for the core. above
    says where the core takes it (layer_mmf_profile()). The default is the
    even split: half above the stack and half below, the same for any
    assembly and unchanged when the stack is mirrored. It only sets how
    the common mode is shared between G and the magnetizing permeance.
    Returns {"names", "G_H", "MLT_mm", "b_w_mm"}.
    """
    if b_w is None:
        b_w = d.r_out_win - d.r_in_win
    if not np.isfinite(b_w) or b_w <= 0:
        raise ValueError("window breadth must be finite and positive")
    names = [w.name for w in plan.windings]
    layers = len(stack.layer_windings)
    if above is None:
        above = [0.5] * layers
    t = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0
    sgap = stack.dielectric_mm
    basis = []
    for n in names:
        cur = {m: (1.0 if m == n else 0.0) for m in names}
        basis.append(layer_mmf_profile(plan, stack, cur, above=above))
    mlt = np.pi * (d.r_in_win + d.r_out_win)
    k = len(names)
    G = np.zeros((k, k))
    for i in range(k):
        for j in range(i, k):
            integ = 0.0
            for q in range(layers):
                a, b = basis[i][q], basis[j][q]
                integ += t * (a["F0"] * b["F0"] + a["Fh"] * b["Fh"]
                              + (a["F0"] * b["Fh"] + a["Fh"] * b["F0"]) / 2.0) / 3.0
                if q < layers - 1:               # dielectric above this sheet
                    a1, b1 = basis[i][q + 1], basis[j][q + 1]
                    integ += sgap * (a["Fh"] * b["Fh"] + a1["F0"] * b1["F0"]
                                     + (a["Fh"] * b1["F0"] + a1["F0"] * b["Fh"]) / 2.0) / 3.0
            G[i, j] = G[j, i] = MU0 * (mlt / b_w) * (integ * 1e-3)
    return {"names": names, "G_H": G, "MLT_mm": mlt, "b_w_mm": b_w}


def leakage_star(d: Derived, plan: WindingPlan, stack: Stackup,
                 b_w: float = None) -> dict:
    """Per-winding self-leakage from the STAR (T-model) decomposition.

    Writing x_i = l_i / Ni^2 (leakage permeance per turn^2), each
    measured pair obeys

        L_lk,ij / Ni^2 = x_i + x_j.

    N = 2  : one equation, two unknowns -> the v6.3 convention is kept,
             the pair leakage split half and half (x_1 = x_2), which
             reproduces l_p = L_lk/2 and l_s = (L_lk/2)(Ns/Np)^2 exactly.
    N = 3  : three equations, three unknowns -> exactly determined,
             solved directly. THIS is the two-secondary case.
    N > 3  : over-determined -> least squares, with the residual
             reported. Four windings have six pair leakages and four
             legs, so a star cannot hold them: since v7.9.1 coupling()
             uses leakage_matrix() there and this fit is not used by the
             app. It stays for callers that want the nearest star.

    A NEGATIVE star leg is physical bookkeeping, not an error: it is the
    normal signature of a winding sandwiched between the other two, and
    it is reported in "negative_legs" rather than clipped.
    """
    pw = pairwise_leakage(d, plan, stack, b_w)
    names = pw["names"]
    N = {w.name: float(w.turns) for w in plan.windings}
    k = len(names)
    idx = {n: i for i, n in enumerate(names)}
    if k < 2:
        return {"names": names, "x": {names[0]: 0.0} if names else {},
                "l_H": {n: 0.0 for n in names}, "pairwise": pw,
                "residual": 0.0, "method": "single winding",
                "negative_legs": []}
    rows, rhs = [], []
    for (ni, nj), L in pw["L_lk_H"].items():
        r = np.zeros(k)
        r[idx[ni]] = 1.0
        r[idx[nj]] = 1.0
        rows.append(r)
        rhs.append(L / N[ni] ** 2)
    if k == 2:
        rows.append(np.array([1.0, -1.0]))     # half/half convention
        rhs.append(0.0)
        method = "N=2: half/half split (v6.3 convention)"
    elif k == 3:
        method = "N=3: exact star (T-model) solve"
    else:
        method = "N=%d: least-squares star fit" % k
    A = np.array(rows)
    bvec = np.array(rhs)
    x, *_ = np.linalg.lstsq(A, bvec, rcond=None)
    resid = float(np.max(np.abs(A @ x - bvec))) if len(bvec) else 0.0
    xs = {n: float(x[idx[n]]) for n in names}
    return {"names": names, "x": xs,
            "l_H": {n: xs[n] * N[n] ** 2 for n in names},
            "pairwise": pw, "residual": resid, "method": method,
            "negative_legs": [n for n in names if xs[n] < 0]}


def coupling(d: Derived, plan: WindingPlan, stack: Stackup,
             A_L_nH: float = None, mu_e: float = None,
             A_e_mm2: float = None, l_e_mm: float = None,
             gap_mm: float = 0.0, core: CoreDims = None,
             winding_currents: dict = None, b_w: float = None,
             leakage_model: str = None) -> dict:
    """Full NxN inductance and coupling matrices.

    k is NOT pure geometry: 1 - k^2 ~ L_lk / L_m couples the geometric
    (mu0-path) leakage to the core-path (mu_e-dependent) magnetizing
    permeance. Construction, with Lambda = A_L the shared magnetizing
    permeance and l_i the star self-leakage of winding i:

        L_ii = Ni^2 * Lambda + l_i
        L_ij = Ni * Nj * Lambda            (i != j)
        k_ij = L_ij / sqrt(L_ii * L_jj)

    At two windings this is bit-identical to v6.3. At three (one
    primary, two secondaries) the l_i come from the exact star solve of
    the three pairwise window integrals - so k(S1,S2) is a real number
    out of the geometry, not an assumption.

    v7.9.1, four or more windings: no star reproduces every pair leakage,
    so the leakage part is the full matrix of leakage_matrix(),
        L = Lambda * N N' + G,
    exact for every pair and every other balanced set of currents, and
    positive definite at any permeance. "leakage_form" is "star" or
    "matrix" and "leakage_H" holds the leakage part either way (a
    diagonal for the star).

    v7.10.1, three windings: the star is exact for the three pairs, but
    with a negative leg it can store negative energy for other currents
    once the magnetizing permeance is small (a wide gap, few turns), and
    the matrix it builds is then not positive definite. Up to v7.10.0
    that stopped Coupling and the LTspice export on a stack that can be
    built. The same matrix form is now used there as for four windings,
    which is passive at any permeance and gives the same three pair
    leakages; "leakage_fallback" is True when that happened, and "star"
    still holds the star that was set aside. leakage_model="matrix" asks
    for the matrix form of three windings outright (a gap sweep that has
    to stay in one form); it changes nothing for other winding counts.

    Legacy keys L_p_H / L_s_H / M_H / k / L_lk_H are still returned,
    referred to the primary and the FIRST secondary, so v6.3 callers
    keep working.
    """
    ws = plan.windings
    # v7.0: a single winding (inductor) is allowed - the "matrix" is
    # 1x1 (L = N^2 * A_L at the chosen gap), k trivially 1, no pairs.
    if core is None:
        core = CoreDims()
    validate_center_gap(core, gap_mm)
    names = [w.name for w in ws]
    if leakage_model not in (None, "matrix"):
        raise ValueError('leakage_model must be None or "matrix"')
    as_matrix = len(names) > 3
    if as_matrix:
        pairs = pairwise_leakage(d, plan, stack, b_w)
        star = {"names": names, "x": {}, "l_H": {}, "pairwise": pairs, "residual": 0.0,
                "method": "N=%d: full leakage matrix, no star fitted" % len(names),
                "negative_legs": []}
        leak = leakage_matrix(d, plan, stack, b_w)["G_H"]
    else:
        star = leakage_star(d, plan, stack, b_w)
        leak = np.diag([star["l_H"][n] for n in names])
    if A_L_nH is None:
        A_L_nH = magnetizing_inductance(plan, None, mu_e, A_e_mm2,
                                        l_e_mm)["A_L_nH"]
    if gap_mm > 0:
        A_L_nH = gapped_A_L_nH(A_L_nH, gap_mm, core.A_e_mm2)
    if not np.isfinite(A_L_nH) or A_L_nH <= 0:
        raise ValueError("A_L must be finite and positive")
    lam = A_L_nH * 1e-9
    N = np.array([float(w.turns) for w in ws])
    L = lam * np.outer(N, N)
    if as_matrix:
        L = L + leak
    else:
        for i, n in enumerate(names):
            L[i, i] += star["l_H"][n]

    def passive(M):
        return not (np.min(np.linalg.eigvalsh(M)) < -1e-12 * max(np.diag(M)) or np.any(np.diag(M) <= 0))

    fallback = False
    if not as_matrix and len(names) == 3 and (leakage_model == "matrix" or not passive(L)):
        # v7.10.1: the star is set aside for the window-field energy matrix
        leak = leakage_matrix(d, plan, stack, b_w)["G_H"]
        L = lam * np.outer(N, N) + leak
        as_matrix = fallback = True
        star = dict(star, method="N=3: the star is not passive at this permeance; "
                                 "full leakage matrix used")
    if not passive(L):
        raise ValueError("the leakage-star model gives a nonphysical inductance matrix "
                         "at this permeance; use the pairwise leakage results or a field solve"
                         if not as_matrix else
                         "the inductance matrix is not positive definite; check the stack")
    dg = np.sqrt(np.diag(L))
    K = L / np.outer(dg, dg)

    wp = next(w for w in ws if w.role == "primary")
    secs = [w for w in ws if w.role == "secondary"]
    ip = names.index(wp.name)
    isec = names.index(secs[0].name) if secs else (1 if len(names) > 1
                                                  else 0)
    pair = ((wp.name, secs[0].name) if secs
            else tuple(names[:2]) if len(names) > 1
            else (names[0], names[0]))
    pair_profiles = star["pairwise"]["profiles"]
    profile = pair_profiles.get(pair)
    if profile is None and pair[::-1] in pair_profiles:
        # The stored pair is referred to its first winding. Reverse
        # referral scales the energy and leakage by (Np/Ns)^2.
        profile = dict(pair_profiles[pair[::-1]])
        factor = (N[ip] / N[isec]) ** 2
        profile["L_lk_H"] *= factor
        profile["integral_F2_dz_mm"] *= factor
    L_lk_leg = profile["L_lk_H"] if profile is not None else 0.0
    return {"names": names, "turns": N, "L_H": L, "k_matrix": K,
            "A_L_nH": A_L_nH, "star": star,
            "leakage_form": "matrix" if as_matrix else "star", "leakage_H": leak,
            "leakage_fallback": fallback,
            "leakage_pairs_H": star["pairwise"]["L_lk_H"],
            # ---- legacy two-winding view (primary / first secondary) --
            "k": float(K[ip, isec]), "L_p_H": float(L[ip, ip]),
            "L_s_H": float(L[isec, isec]), "M_H": float(L[ip, isec]),
            "L_lk_H": float(L_lk_leg),
            "one_minus_k": float(1 - K[ip, isec]),
            "leakage": profile}


def _fmt_matrix(names, M, unit, fmt="%9.3f", indent="   ") -> list:
    """Render an NxN matrix as monospace text lines with row/col labels."""
    w = max(9, max(len(n) for n in names) + 1)
    head = indent + " " * (w + 2) + " ".join(("%*s" % (9, n))
                                             for n in names)
    lines = ["%s" % head]
    for i, n in enumerate(names):
        row = " ".join(fmt % M[i][j] for j in range(len(names)))
        lines.append("%s%*s  %s" % (indent, w, n, row))
    return lines


def render_coupling_fig(fig, d: Derived, plan: WindingPlan, stack: Stackup,
                        material_name: str, mat: dict, gap_mm: float = 0.0,
                        core: CoreDims = None,
                        t_adh_um: float = 0.0) -> dict:
    """STANDARD DELIVERABLE: inductance / coupling report.

    Left: text - material data (with A_L provenance), A_L at the chosen
    center-post gap, the NxN L and k matrices, the pairwise leakages and
    star legs, assumptions. Right: L_p and the primary-to-secondary
    couplings versus center-post gap with the chosen gap marked.
    """
    if core is None:
        core = CoreDims()
    A_Lg = resolve_A_L_nH(mat, core, gap_mm, t_adh_um)
    A_ideal = resolve_A_L_nH(mat, core, gap_mm, t_adh_um, mating="ideal")
    capped = A_Lg < A_ideal * (1 - 1e-12)      # v7.9.1: held at the catalog value
    res = coupling(d, plan, stack, A_L_nH=A_Lg, gap_mm=0.0, core=core)
    res["A_L_ideal_nH"], res["A_L_capped"] = A_ideal, capped
    names = res["names"]
    nW = len(names)
    # v7.10.1: the tolerance of the mated set, varied as a set (inductance_tolerance());
    # for the first primary, whose magnetizing inductance N² A_L it is
    first = next((w for w in plan.windings if w.role == "primary"), plan.windings[0])
    band = inductance_tolerance(mat, core, first.turns, gap_mm, t_adh_um)
    if band is not None:
        band = dict(band, winding=first.name)
    res["tolerance"] = band
    ax1, ax2 = fig.subplots(1, 2, width_ratios=[3, 2])
    star = res["star"]
    chain = mat.get("A_L_model") == "mu_i_chain"
    lines = [
        "core: %s (%s), material %s  (%s)"
        % (getattr(core, "name", "ER-class"), core.assembly_type,
           material_name, mat["f_range"]),
        ("A_L = %.0f nH: the catalog value for the mated set. mu_i = %d with the\n"
         "faces touching and no interface would give %.0f nH."
         % (A_Lg, mat["mu_i"], A_ideal)) if capped else
        ("mu_i = %d -> A_L(g=%.3f mm, t_adh=%g um) = %.0f nH"
         % (mat["mu_i"], gap_mm, t_adh_um, A_Lg)) if chain else
        ("mu_i = %d, ungapped A_L0 = %.0f nH [%s]"
         % (mat["mu_i"], mat["A_L0_nH"], mat["A_L0_source"])),
    ]
    if chain:
        lines.append(
            "reluctance chain: core(mu_i) + (g+t)/A_post + t/A_legs"
            "  (A = %.1f / %.1f mm2)"
            % (core.center_post_area_mm2, core.outer_legs_area_mm2))
        if mat.get("A_L0_nH"):
            t_cat = None
            if gap_mm == 0:
                Rcat = MU0 / (mat["A_L0_nH"] * 1e-9)
                Rc = core.l_e_mm * 1e-3 / (mat["mu_i"]
                                           * core.A_e_mm2 * 1e-6)
                t_cat = max(Rcat - Rc, 0.0) / (
                    1.0 / (core.center_post_area_mm2 * 1e-6)
                    + 1.0 / (core.outer_legs_area_mm2 * 1e-6)) * 1e6
            lines.append(
                "vendor catalog A_L = %.0f nH +/-%s%%  (equiv. lapped "
                "interface %s)"
                % (mat["A_L0_nH"], mat.get("A_L0_tol_pct", "?"),
                   ("%.2f um" % t_cat) if t_cat is not None else "n/a"))
    flux_refs = mat.get("B_reference_mT") or {
        t: mat.get(f"B_mT_{t}C") for t in (25, 100)}
    flux_labels = [f"{b:g} mT ({t:g} °C)" for t, b in sorted(flux_refs.items()) if b]
    if flux_labels:
        lines.append("Material flux reference " + ", ".join(flux_labels))
    lines += [
        "",
        "windings: " + ",  ".join(
            "%s = %dT x %dp (%s)" % (w.name, w.turns, w.parallel, w.role)
            for w in plan.windings),
        "center-post gap g = %.3f mm, adhesive t = %g um -> A_L = %.0f nH"
        % (gap_mm, t_adh_um, A_Lg),
        "   Center separation g + t; outer-leg separation t.",
        "   Gap fringing is omitted. Its effect depends on geometry.",
        "",
        ("L matrix (%dx%d, uH):" % (nW, nW)) if nW > 1 else "INDUCTANCE:",
    ]
    if nW == 1:
        # v7.0 single-winding (inductor) view: the quantity of interest
        # is L(gap, t_adh) itself, plus the A_L tolerance band.
        w0 = plan.windings[0]
        L0 = float(res["L_H"][0, 0])
        lines += [
            "single winding: L = N^2 * A_L(g, t_adh)",
            "",
            "   N = %d turns x %d parallel" % (w0.turns, w0.parallel),
            "   A_L(g=%.3f mm, t=%g um) = %.0f nH" % (gap_mm, t_adh_um,
                                                      A_Lg),
            "   L = %.3f uH" % (L0 * 1e6),
        ]
        if band is not None:
            what = ("catalog A_L tolerance of the set" if band["basis"] == "set"
                    else "mu_i tolerance of the material (the catalog gives none for the set)")
            sign = "" if isinstance(band["tol"], str) else "+/-"
            if gap_mm > 0 or t_adh_um > 0:
                # v7.1.3: through the reluctance chain, where a dominant gap leaves the
                # core a small share. v7.10.1: the set varies as a set, so the band starts
                # at the ungapped tolerance and narrows as the gap grows.
                lines.append("   %s %s%s%%, through the gap" % (what, sign, band["tol"]))
                lines.append(
                    "   %.3f .. %.3f uH  (%+.1f%% / %+.1f%%)"
                    % (band["L_low_H"] * 1e6, band["L_high_H"] * 1e6,
                       (band["L_low_H"] / L0 - 1) * 100, (band["L_high_H"] / L0 - 1) * 100))
                g_low = max(0.0, gap_mm - 0.010)
                g_high = min(np.nextafter(core.window_total_nom, 0.), gap_mm + 0.010)
                al_low = resolve_A_L_nH(mat, core, g_low, t_adh_um)
                al_high = resolve_A_L_nH(mat, core, g_high, t_adh_um)
                lines.append("   Gap %.4f to %.4f mm changes nominal L by %+.2f%% to %+.2f%%"
                             % (g_low, g_high, 100*(al_low/A_Lg-1), 100*(al_high/A_Lg-1)))
                lines.append("   The band above holds the gap and the bondline at their entered values.")
            else:
                lines.append("   %s %s%s%%" % (what, sign, band["tol"]))
                lines.append("   %.3f .. %.3f uH" % (band["L_low_H"] * 1e6, band["L_high_H"] * 1e6))
        lines += [
            "",
            "no partner winding: coupling / leakage n/a;",
            "intra-winding capacitance is on the Capacitances",
            "report. Confirm the gapped inductance with a field solve",
            "or a measurement of the assembled part.",
        ]
    else:
        lines += _fmt_matrix(names, res["L_H"] * 1e6, "uH")
        lines += ["", "coupling matrix k:"]
        lines += _fmt_matrix(names, res["k_matrix"], "-", fmt="%9.6f")
        # v7.10.1: the termination is stated. This is the pair carrying equal and opposite
        # ampere-turns with the others open; a partner shorted at its terminals leaves a
        # little less at a finite magnetizing inductance (L11 - L12²/L22 of the matrix above).
        lines += ["", "pairwise leakage (geometry only, referred to the FIRST name;",
                  "equal and opposite ampere-turns in the pair, the others open):"]
        for (a, b), v in res["leakage_pairs_H"].items():
            lines.append(
                "   L_lk(%s,%s) = %7.1f nH      1 - k = %.3e"
                % (a, b, v * 1e9,
                   1 - res["k_matrix"][names.index(a)][names.index(b)]))
        if res["leakage_form"] == "matrix":
            lines += ["", "leakage matrix (nH): the window-field energy for any set of",
                      "currents is 1/2 I'GI."]
            lines += (["The three-leg star of this stack is not passive at this",
                       "inductance: with its negative leg (%s) some currents would"
                       % (", ".join(star["negative_legs"]) or "none"),
                       "store negative energy. The matrix is used instead (v7.10.1);",
                       "the three pair leakages above are the same in both."]
                      if res.get("leakage_fallback") else
                      ["More than three windings have more pairs",
                       "than a star has legs, so no star is fitted (v7.9.1)."])
            lines += ["A net MMF is returned half above and half below the stack."]
            lines += _fmt_matrix(names, res["leakage_H"] * 1e9, "nH")
        else:
            lines += ["", "star (T-model) self-leakage legs  [%s]"
                      % star["method"]]
        for n in (names if res["leakage_form"] == "star" else ()):
            lines.append("   l_%-4s = %7.1f nH   (x = %.4f nH/T^2)"
                         % (n, star["l_H"][n] * 1e9, star["x"][n] * 1e9))
        if star["negative_legs"] and res["leakage_form"] == "star":
            lines.append("   NOTE: negative leg on %s - normal for a "
                         "winding" % ", ".join(star["negative_legs"]))
            lines.append("   sandwiched between the others; it is "
                         "bookkeeping,")
            lines.append("   not a negative inductance. Pair values above "
                         "are")
            lines.append("   the measurable quantities.")
        if star["residual"] > 1e-12:
            lines.append("   star fit residual %.2e H/T^2 "
                         "(over-determined)" % star["residual"])
        lines += [
            "",
            "leakage model: 1D window MMF energy, mu0 paths only",
            "(b_w = %.2f mm, MLT = %.1f mm); tab/via fields excluded;"
            % (res["leakage"]["b_w_mm"], res["leakage"]["MLT_mm"]),
            # v7.10.1: the set's tolerance where the catalog gives one, and the material's beside it
            "Tolerance: catalog A_L of the set +/-%s%%, material mu_i +/-%s%%."
            % (mat.get("A_L0_tol_pct") if mat.get("A_L0_tol_pct") is not None else "?",
               mat.get("mu_i_tol_pct") if mat.get("mu_i_tol_pct") is not None else "?"),
        ]
        if band is not None:
            small = band["L_high_H"] < 1e-6
            lines.append("%s magnetizing inductance N^2 A_L over the %s tolerance%s: %s .. %s %s."
                         % (band["winding"], "set's" if band["basis"] == "set" else "material's",
                            ", through the gap" if gap_mm > 0 or t_adh_um > 0 else "",
                            *(("%.2f" % (band[k] * 1e9) if small else "%.3f" % (band[k] * 1e6))
                              for k in ("L_low_H", "L_high_H")), "nH" if small else "uH"))
        lines.append("Let Maxwell arbitrate.")
    ax1.axis("off")
    ax1.text(0.02, 0.98, "\n".join(lines), va="top", ha="left",
             fontsize=8 if nW > 2 else 9, family="monospace",
             transform=ax1.transAxes)

    gap_bound = np.nextafter(core.window_total_nom, 0.0)
    gaps = np.linspace(0, min(max(0.5, 1.1 * gap_mm), gap_bound), 60)
    # v7.10.1: the sweep stays in the leakage form of the design point. In the matrix
    # form that is every gap; a star that is passive at the design gap is followed
    # for as long as it stays passive, and the sweep ends there.
    held = "matrix" if res.get("leakage_fallback") else None
    cs = []
    for g in gaps:
        c = coupling(d, plan, stack, A_L_nH=resolve_A_L_nH(mat, core, g, t_adh_um),
                     gap_mm=0.0, core=core, leakage_model=held)
        if held is None and c["leakage_fallback"]:
            break
        cs.append(c)
    res["sweep_end_mm"] = None if len(cs) == len(gaps) else float(gaps[len(cs) - 1])
    gaps = gaps[:len(cs)]
    ax2.plot(gaps, [c["L_p_H"] * 1e6 for c in cs], color="#b03030", lw=1.6,
             label="L_p (uH)")
    ax2.set_xlabel("center-post gap (mm)")
    ax2.set_ylabel("L_%s (uH)" % next(w.name for w in plan.windings if w.role == "primary"), color="#b03030")
    ax2.tick_params(axis="y", labelcolor="#b03030")
    ax2b = ax2.twinx()
    pairs = [(i, j) for i in range(nW) for j in range(i + 1, nW)]
    for pi, (i, j) in enumerate(pairs):
        ax2b.plot(gaps, [c["k_matrix"][i][j] for c in cs], lw=1.4,
                  color=["#3060b0", "#2ca02c", "#9467bd"][pi % 3],
                  label="k(%s,%s)" % (names[i], names[j]))
    if pairs:
        ax2b.set_ylabel("k", color="#3060b0")
        if len(pairs) > 1:
            ax2b.legend(fontsize=7, loc="lower left")
    else:
        ax2b.set_visible(False)      # v7.0: single winding - no k curve
    ax2.axvline(gap_mm, color="#888888", ls="--", lw=1)
    ax2.set_title("gap sensitivity at t_adh = %g um (chosen gap marked)"
                  % t_adh_um + ("" if res["sweep_end_mm"] is None else
                                "\nends at %.3f mm: the three-leg star is not passive beyond"
                                % res["sweep_end_mm"]), fontsize=10)
    ax2.grid(True, lw=0.3, alpha=0.4)
    fig.suptitle(("Inductance (single winding) - compare against Maxwell "
                  "magnetostatic solve") if nW == 1 else
                 ("Inductance matrix & coupling (%dx%d) - compare against "
                  "Maxwell magnetostatic / eddy solve" % (nW, nW)),
                 fontsize=10)
    return res


# ------------------------------------------------------------------------------
# 13. OPERATING POINT: FLUX / SATURATION, CORE LOSS, COPPER LOSS, J CHECK
# ------------------------------------------------------------------------------

STEINMETZ_ALPHA_ASSUMED = 2.5   # used ONLY when evaluating off the anchor
                                # frequency; both anchor points sit at one f,
                                # so alpha cannot be fitted from them


def mating_gap_ratio(mat: dict) -> float:
    """Fitted g/l_e for the mated core halves, from the datasheet pair
    (mu_i, mu_e) via the series-reluctance identity 1/mu_e = 1/mu_i +
    g/l_e. The ER23 3F35 and 3F36 entries give 3.54 and 3.53 um
    independently - a real mechanical gap, agreeing to 0.4%, which is
    why mu_e(f) below can be derived rather than merely scaled."""
    return 1.0 / mat["mu_e"] - 1.0 / mat["mu_i"]


def mu_r_at(grade: str, f_hz: float) -> float:
    """MATERIAL relative permeability at f, interpolated from the ACT
    mu(f) table (piecewise-linear, matching Maxwell's pwl())."""
    tab = MATERIAL_LIBRARY[grade]["mu"]
    return float(np.interp(f_hz, [p[0] for p in tab], [p[1] for p in tab]))


def mu_e_at(mat: dict, grade: str, f_hz: float) -> float:
    """EFFECTIVE core permeability at f: the ACT material mu(f) put in
    series with the fitted mating gap. At f=0 this returns the datasheet
    mu_e exactly, so existing (validated) results are preserved."""
    return 1.0 / (1.0 / mu_r_at(grade, f_hz) + mating_gap_ratio(mat))


def A_L_at(mat: dict, grade: str, f_hz: float) -> float:
    """A_L (nH) scaled from the datasheet A_L0 by mu_e(f)/mu_e(0)."""
    return mat["A_L0_nH"] * mu_e_at(mat, grade, f_hz) / mat["mu_e"]


def steinmetz_act(grade: str, mat: dict = None,
                  anchor_to_datasheet: bool = True) -> dict:
    """Maxwell 'Power Ferrite' coefficients:  Pv[W/m3] = cm*f[Hz]^x*B[T]^y

    x and y are measured fits from the ACT database and REPLACE the
    alpha that this toolkit previously had to assume (2.5) - for 3F35
    the true frequency exponent is 1.577, which changes core loss away
    from the reference frequency substantially.

    The published cm is fitted at the ACT's own (unstated, evidently
    lower) temperature: for 3F35 it predicts ~187 kW/m3 at 500 kHz /
    50 mT versus the 100 C datasheet value of 119.4, i.e. ~1.6x high.
    With anchor_to_datasheet=True (default) x and y are kept but cm is
    re-fitted to the material's own 100 C anchor point, which is the
    combination to trust for a 100 C loss budget.
    """
    a = MATERIAL_LIBRARY[grade]
    out = {"x": a["x"], "y": a["y"], "cm_published": a["cm"],
           "density_kg_m3": a["density_kg_m3"],
           "conductivity_S_m": a["conductivity_S_m"], "cm": a["cm"],
           "anchored": False, "source": "ACT database (MIT)"}
    if anchor_to_datasheet and mat is not None:
        f_ref, B_ref_mT, Pv_ref_kW = mat["loss_pts_100C"][0]
        Pv_ref = Pv_ref_kW * 1e3                       # W/m3
        out["cm"] = Pv_ref / (f_ref ** a["x"]
                              * (B_ref_mT / 1000.0) ** a["y"])
        out["anchored"] = True
        out["anchor"] = (f_ref, B_ref_mT, Pv_ref_kW)
        out["source"] = ("ACT x/y (MIT) + cm re-anchored to %s"
                         % mat["loss_source"])
    return out


def core_loss_act_W(grade: str, mat: dict, core: CoreDims, f_hz: float,
                    B_ac_mT: float,
                    anchor_to_datasheet: bool = True) -> dict:
    """Core loss (W) from the ACT Power-Ferrite coefficients."""
    st = steinmetz_act(grade, mat, anchor_to_datasheet)
    Pv = st["cm"] * f_hz ** st["x"] * (B_ac_mT / 1000.0) ** st["y"]
    return {"Pv_kW_m3": Pv / 1e3, "P_W": Pv * core.V_e_mm3 * 1e-9,
            "fit": st}


def ferroxcube_Pv_kW_m3(cl: dict, f_hz: float, B_mT: float,
                        T_C: float = 100.0) -> dict:
    """Ferroxcube piecewise Steinmetz with temperature polynomial.

        Pv [W/m3] = Cm * f^x * B^y * (Ct2*T^2 - Ct1*T + Ct)
        f in Hz, B in TESLA, T in degrees C

    (the vendor workbook tabulates Pv in mW/cm3, which is kW/m3, i.e.
    the expression above divided by 1000 - verified against the
    workbook's own computed cells to 1e-6 relative.)

    Coefficients are banded in frequency and the bands are NOT
    continuous across their joins, so the band must be picked from the
    operating frequency. Outside the tabulated span the nearest band is
    used and out_of_range is set - Ferroxcube did not characterise the
    material there and the extrapolation is the caller's risk.

    v7.9.1 band rule, as in the vendor workbook: a band takes its lower
    edge and leaves its upper edge to the band above (lower <= f < upper).
    The highest band keeps its own upper edge, the last frequency the
    material is tabulated at. A frequency that falls between two bands (the
    workbook leaves 1 Hz between some) takes the nearer band and sets
    between_bands; it is inside the tabulated span, so out_of_range stays
    false. Within 10 % of a join, near_join gives what the band on the
    other side returns at the same point: the two laws do not meet there.
    """
    if not np.isfinite(f_hz) or f_hz <= 0:
        raise ValueError("loss frequency must be positive and finite")
    if not np.isfinite(B_mT) or B_mT < 0 or not np.isfinite(T_C):
        raise ValueError("loss model needs finite temperature and nonnegative flux amplitude")
    bands = sorted(cl["bands"], key=lambda b: b["f_min_Hz"])

    def law(b, f):
        k = b["Ct2"] * T_C ** 2 - b["Ct1"] * T_C + b["Ct"]
        return b["Cm"] * f ** b["x"] * (B_mT / 1000.0) ** b["y"] * k / 1e3, k

    band, oor, between = None, False, False
    for i, b in enumerate(bands):
        top = i == len(bands) - 1 and f_hz == b["f_max_Hz"]
        if b["f_min_Hz"] <= f_hz < b["f_max_Hz"] or top:
            band = b
            break
    if band is None:
        oor = not bands[0]["f_min_Hz"] <= f_hz <= bands[-1]["f_max_Hz"]
        between = not oor
        # Some workbook boundaries are separated by 1 Hz. A frequency there
        # belongs to the closest band, not the last band in the file.
        band = min(bands, key=lambda b: min(abs(f_hz - b["f_min_Hz"]),
                                             abs(f_hz - b["f_max_Hz"])))
    tv = cl.get("T_valid_C")
    t_oor = bool(tv) and not (tv[0] <= T_C <= tv[1])
    Pv, kT = law(band, f_hz)
    near = None
    at = next(i for i, b in enumerate(bands) if b is band)
    for lower, upper in zip(bands[:-1], bands[1:]):
        join = upper["f_min_Hz"]
        distance = abs(f_hz / join - 1.0)
        if (band is not lower and band is not upper) or distance > 0.10:
            continue
        if near is not None and distance >= near["distance"]:
            continue
        other = lower if band is upper else upper
        Pv_other = law(other, f_hz)[0]
        below_at_join = law(lower, join)[0]
        near = {"f_join_Hz": join, "side": "above" if band is upper else "below",
                "distance": distance,
                "other_band_Hz": (other["f_min_Hz"], other["f_max_Hz"]),
                "other_alpha": other["x"],
                "Pv_other_kW_m3": Pv_other,
                "ratio": (Pv_other / Pv) if Pv > 0 else None,
                "step_at_join": ((law(upper, join)[0] / below_at_join)
                                 if below_at_join > 0 else None)}
    return {"Pv_kW_m3": Pv, "band": band, "k_T": kT, "band_index": at,
            "out_of_range": oor, "between_bands": between,
            "near_join": near, "T_out_of_range": t_oor}


def _fit_loss_points(points, f_hz, T_C):
    """Fit log(Pv) = log(k) + alpha log(f) + beta log(B) at one temperature."""
    # Mixing different-temperature data into one fit would attribute the
    # temperature dependence to frequency or flux. Use the nearest measured T.
    temperatures = sorted({point["T_C"] for point in points})
    ref_temp = min(temperatures, key=lambda temp: abs(temp - T_C))
    rows = [p for p in points if p["T_C"] == ref_temp]
    anchor = min(rows, key=lambda p: abs(p["f_kHz"] - 300))
    f_ref, B_ref = anchor["f_kHz"], anchor["B_mT"]
    f = np.log([p["f_kHz"] / f_ref for p in rows])
    B = np.log([p["B_mT"] / B_ref for p in rows])
    powers = np.log([p["Pv_kW_m3"] for p in rows])
    regressors = np.column_stack((np.ones(len(rows)), f, B))
    coeff, _, rank, _ = np.linalg.lstsq(regressors, powers, rcond=None)
    assumed = []
    if rank == 3:
        log_ref, alpha, beta = coeff
    else:
        # Too few independent conditions to estimate both exponents. Keep
        # the legacy defaults for whichever exponent the data cannot resolve.
        alpha, beta = STEINMETZ_ALPHA_ASSUMED, 2.5
        if np.ptp(f) > 0:
            log_ref, alpha = np.linalg.lstsq(regressors[:, :2],
                                             powers - beta * B, rcond=None)[0]
            assumed.append("beta")
        elif np.ptp(B) > 0:
            log_ref, beta = np.linalg.lstsq(regressors[:, (0, 2)],
                                            powers - alpha * f, rcond=None)[0]
            assumed.append("alpha")
        else:
            log_ref = np.mean(powers)
            assumed = ["alpha", "beta"]
    f_bounds = min(p["f_kHz"] for p in rows), max(p["f_kHz"] for p in rows)
    note = f"Log fit to {len(rows)} datasheet point(s) at {ref_temp:g} C"
    if assumed:
        note += ", assumed " + " and ".join(assumed)
    return {"beta": float(beta), "alpha": float(alpha), "f_ref_hz": f_ref * 1e3,
            "B_ref_mT": B_ref, "Pv_ref_kW_m3": float(np.exp(log_ref)),
            "B_range_mT": (min(p["B_mT"] for p in rows), max(p["B_mT"] for p in rows)),
            "T_ref_C": ref_temp, "T_out_of_range": T_C != ref_temp,
            "alpha_assumed": "alpha" in assumed,
            "out_of_range": f_hz is not None and not f_bounds[0] <= f_hz / 1e3 <= f_bounds[1],
            "source": note}


def steinmetz_fit(mat: dict, f_hz: float = None,
                  T_C: float = 100.0) -> dict:
    """Steinmetz parameters for Pv = k * f^alpha * B^beta.

    Priority:
    1. JSON material model with core_loss.modeled == True: Cm, x, y are
       taken verbatim (Pv[kW/m3] = Cm * f[Hz]^x * B[T]^y, the vendor
       convention) and re-anchored to a reference point.
    2. JSON loss reference points: log-space fit to one temperature.
       Sparse point sets retain documented defaults for unidentified exponents.
    3. Legacy loss_pts_100C tables: same-frequency two-point fit.
    Raises ValueError when the model has neither coefficients nor loss data.
    """
    cl = mat.get("core_loss") or {}
    if cl.get("model") == "ferroxcube_piecewise" and cl.get("bands"):
        f0 = f_hz if f_hz else 100e3
        B0 = 100.0                                   # mT anchor
        r = ferroxcube_Pv_kW_m3(cl, f0, B0, T_C)
        b = r["band"]
        return {"beta": b["y"], "alpha": b["x"], "f_ref_hz": f0,
                "B_ref_mT": B0, "Pv_ref_kW_m3": r["Pv_kW_m3"],
                "T_C": T_C, "k_T": r["k_T"],
                "band_Hz": (b["f_min_Hz"], b["f_max_Hz"]),
                "out_of_range": r["out_of_range"],
                "between_bands": r["between_bands"],
                "T_out_of_range": r["T_out_of_range"],
                "source": ("Ferroxcube Steinmetz coefficients workbook, "
                           "%.0f-%.0f kHz band%s"
                           % (b["f_min_Hz"] / 1e3, b["f_max_Hz"] / 1e3,
                              "  *** EXTRAPOLATED: %.0f kHz is outside the "
                              "tabulated range ***" % (f0 / 1e3)
                              if r["out_of_range"] else
                              " (between two workbook bands: the nearer one)"
                              if r["between_bands"] else ""))}
    if cl.get("modeled"):
        f0, B0 = 100e3, 100.0
        Pv0 = cl["Cm"] * f0 ** cl["x"] * (B0 * 1e-3) ** cl["y"]
        return {"beta": cl["y"], "alpha": cl["x"], "f_ref_hz": f0,
                "B_ref_mT": B0, "Pv_ref_kW_m3": Pv0,
                "source": "material model Steinmetz (Cm, x, y)"}
    pts = mat.get("loss_reference_points")
    if pts:
        return _fit_loss_points(pts, f_hz, T_C)
    if "loss_pts_100C" in mat:
        (f1, B1, P1_), (f2, B2, P2_) = mat["loss_pts_100C"]
        assert f1 == f2, "anchor points must share a frequency"
        beta = np.log(P2_ / P1_) / np.log(B2 / B1)
        return {"beta": beta, "alpha": STEINMETZ_ALPHA_ASSUMED,
                "f_ref_hz": f1, "B_ref_mT": B1, "Pv_ref_kW_m3": P1_,
                "alpha_assumed": True, "T_ref_C": 100.0,
                "B_range_mT": (min(B1, B2), max(B1, B2)),
                "out_of_range": f_hz is not None and not np.isclose(f_hz, f1, rtol=0, atol=1e-6),
                "T_out_of_range": T_C != 100.0,
                "source": mat["loss_source"]}
    raise ValueError(
        "core loss is not modeled for material '%s' (core_loss.modeled "
        "is false and no reference points are given); pick a *_loss "
        "model or add loss data to the materials JSON"
        % mat.get("model_name", "?"))


def core_loss_W(mat: dict, core: CoreDims, f_hz: float,
                B_ac_mT: float, T_C: float = 100.0) -> dict:
    """Core loss (W) for a sinusoidal-equivalent AC flux amplitude B_ac.

    Pv = Pv_ref * (f/f_ref)^alpha * (B/B_ref)^beta, times Ve. For the
    non-sinusoidal converter flux this ordinary-Steinmetz estimate is a
    first cut; alpha is assumed off-reference (flagged in the result)."""
    if not np.isfinite(f_hz) or f_hz <= 0 or not np.isfinite(T_C):
        raise ValueError("core loss needs positive finite frequency and finite temperature")
    if not np.isfinite(B_ac_mT) or B_ac_mT < 0:
        raise ValueError("core loss needs a nonnegative finite flux amplitude")
    fit = steinmetz_fit(mat, f_hz, T_C)
    Pv = (fit["Pv_ref_kW_m3"] * (f_hz / fit["f_ref_hz"]) ** fit["alpha"]
          * (B_ac_mT / fit["B_ref_mT"]) ** fit["beta"])          # kW/m3
    b_range = fit.get("B_range_mT")
    cl = mat.get("core_loss") or {}
    banded = (ferroxcube_Pv_kW_m3(cl, f_hz, B_ac_mT, T_C)
              if cl.get("model") == "ferroxcube_piecewise" and cl.get("bands") else None)
    return {"Pv_kW_m3": Pv,
            "B_out_of_range": b_range is not None and not b_range[0] <= B_ac_mT <= b_range[1],
            "P_W": Pv * 1e3 * core.V_e_mm3 * 1e-9,
            "fit": fit,
            # v7.9.1: what the band on the other side of a join gives here
            "near_join": banded["near_join"] if banded else None,
            "between_bands": bool(banded and banded["between_bands"]),
            "out_of_range": fit.get("out_of_range", False),
            "T_out_of_range": fit.get("T_out_of_range", False),
            "alpha_assumed": (abs(f_hz - fit["f_ref_hz"]) > 1e-6
                              and fit.get("alpha_assumed", False))}


def flux_reference_mT(mat: dict, temp_C: float):
    """Interpolate the catalog flux reference within its temperature range."""
    refs = mat.get("B_reference_mT")
    if refs is None:
        refs = {t: mat.get(f"B_mT_{t}C") for t in (25, 100)}
    points = sorted((float(t), v) for t, v in refs.items() if v is not None and v > 0)
    if points and points[0][0] <= temp_C <= points[-1][0]:
        temps, bounds = zip(*points)
        return float(np.interp(temp_C, temps, bounds))
    return None


def operating_point(d: Derived, plan: WindingPlan, stack: Stackup,
                    core: CoreDims, mat: dict, V_on: float, t_on_s: float,
                    f_sw_hz: float, I_rms: dict, temp_C: float = 100.0,
                    gap_mm: float = 0.0, J_limit_A_mm2: float = 30.0,
                    R_turn_dc: float = None,
                    acr_3d_factor: float = 1.0,
                    loss_grade: str = None,
                    t_adh_um: float = 0.0, B_start_mT: float = None,
                    waveform: str = "auto", harmonics: int = None,
                    pcb_bottom_clearance_mm: float = None,
                    via_dT_C: float = 10.0, mmf_return="core", *,
                    reset_duty: float = None, ramp_inductance_H: float = None) -> dict:
    """Design verdict at one operating point.

    Flux swing follows Faraday's law on the first primary. With a known
    signed starting flux, check the maximum absolute endpoint over the
    positive voltage pulse. An ungapped transformer defaults to an ideal
    zero-start forward estimate. Other designs need a starting flux for an
    absolute comparison.

    Core loss uses a single-excursion iGSE estimate for a specified reset
    duration (reset_duty as a fraction of the period). A blank duration
    assumes equal reset voltage for a forward pulse if it fits, or uses
    the ideal flyback/ripple return ramp when consistent. Otherwise only
    the sine reference at half the swing is reported. An optional
    ramp_inductance_H sets the current slope independently of catalog L_m.

    v7.9.1:
    Flux check. The swing and the core loss use A_e. The comparison with
    the material reference uses the smallest section of the core, A_min,
    where the same flux is denser (B_peak_min_mT; equal to B_peak_mT when
    the catalog lists no A_min).

    Copper loss. waveform chooses the current shape of every winding,
    scaled to the RMS entered for it (ideal_winding_waveforms()):
      "auto"     by design: inductor -> "ripple", transformer without a gap
                 -> "pulse", transformer with a gap -> "flyback"
      "pulse", "flyback", "ripple"   as named
      "sine"     the whole RMS as a sine at the switching frequency,
                 secondaries against primaries: what every earlier version
                 did, and right for a resonant converter.
    The DC part of each current meets the DC resistance; the harmonics
    meet the 1-D layer model each at its own frequency and phase
    (copper_loss_waveforms()). acr_3d_factor multiplies the AC part only.
    Net ampere-turns return through the core where its gap is
    (mmf_return="core"; "face" counts them from the top face as v7.9.0
    did, so waveform="sine" with mmf_return="face" is the v7.9.0 copper
    loss). The 1-D model omits the fringe field of both a post cut and a
    nonmagnetic bondline. With net AC ampere-turns and acr_3d_factor
    set to 1, it flags the omitted loss (gap_fringe_excluded). A custom
    factor must account for this contribution (gap_fringe_in_factor).
    Equal sharing is assumed between parallel sheets.

    Checks. B_ok (flux at A_min), J_ok per winding (peak foil current
    density at the RMS entered) and, for plated barrels, via_ok per winding
    (RMS per barrel against the chart value for via_dT_C). "checks" lists
    each with its result; a check that could not be made is None.
    """
    stack.validate(plan)
    for label, value in (("on-voltage", V_on), ("on-time", t_on_s),
                         ("switching frequency", f_sw_hz), ("J limit", J_limit_A_mm2),
                         ("3-D ACR factor", acr_3d_factor)):
        if not np.isfinite(value) or value <= 0:
            raise ValueError(f"{label} must be finite and positive")
    if t_on_s * f_sw_hz >= 1.0:
        raise ValueError("On-time must leave a positive off interval within the switching period.")
    if B_start_mT is not None and not np.isfinite(B_start_mT):
        raise ValueError("Starting flux must be finite when entered.")
    if waveform not in WAVEFORM_SHAPES:
        raise ValueError("waveform must be one of: " + ", ".join(WAVEFORM_SHAPES))
    unknown = set(I_rms) - {w.name for w in plan.windings}
    if unknown:
        raise ValueError("RMS currents supplied for unknown winding(s): " + ", ".join(sorted(unknown)))
    validate_center_gap(core, gap_mm)
    if any(not np.isfinite(i) or i < 0 for i in I_rms.values()):
        raise ValueError("RMS currents must be finite and nonnegative")
    _rho_cu(temp_C)
    wp = next(w for w in plan.windings if w.role == "primary")
    Ae_m2 = core.A_e_mm2 * 1e-6
    dB_mT = V_on * t_on_s / (wp.turns * Ae_m2) * 1e3
    A_min = core.A_min_mm2 if core.A_min_mm2 else core.A_e_mm2
    A_min = min(A_min, core.A_e_mm2)
    B_lim = flux_reference_mT(mat, temp_C)
    shape = waveform
    if shape == "auto":
        shape = ("ripple" if plan.kind == "inductor" else
                 "pulse" if gap_mm == 0 else "flyback")
    from planar_magnetics_igse import matched_reset_fits, operating_core_loss
    auto_forward = shape == "pulse" and (reset_duty is not None or matched_reset_fits(t_on_s * f_sw_hz))
    if B_start_mT is not None:
        start = B_start_mT
        basis = "entered"
        flux_note = f"Start flux {start:g} mT supplied for the positive on-pulse."
    elif plan.kind == "transformer" and gap_mm == 0 and (shape == "sine" or auto_forward):
        # v7.10.1: only a forward-type drive resets. A flyback or ripple
        # waveform chosen for an ungapped transformer keeps its DC flux.
        start = 0.0
        basis = "assumed_zero"
        flux_note = "Conditional forward estimate assumes reset to 0 mT before each on-pulse."
    else:
        start = None
        basis = "unknown"
        flux_note = "Swing only. Enter the signed starting flux to check the on-pulse peak."
    stop = None if start is None else start + dB_mT
    peak = None if start is None else max(abs(start), abs(stop))
    peak_min = None if peak is None else peak * core.A_e_mm2 / A_min
    util = peak_min/B_lim if peak_min is not None and B_lim is not None else None
    if B_lim is None:
        flux_note += " No material flux reference at this temperature."
    cl = mat.get("core_loss") or {}
    if loss_grade in MATERIAL_LIBRARY and mat.get("loss_pts_100C"):
        closs = core_loss_act_W(loss_grade, mat, core, f_sw_hz, dB_mT / 2.0)
        closs["fit"]["T_ref_C"] = 100.0
        closs["T_out_of_range"] = temp_C != 100.0
    elif cl.get("modeled") or mat.get("loss_reference_points") or mat.get("loss_pts_100C"):
        closs = core_loss_W(mat, core, f_sw_hz, dB_mT / 2.0, T_C=temp_C)
    else:
        closs = {"P_W": None, "Pv_kW_m3": None, "fit": None,
                 "note": "No loss data for this material model."}
    A_Lg = resolve_A_L_nH(mat, core, gap_mm, t_adh_um)
    L_m = wp.turns ** 2 * A_Lg * 1e-9
    if ramp_inductance_H is not None and (not np.isfinite(ramp_inductance_H)
                                          or ramp_inductance_H <= 0):
        raise ValueError("Ramp inductance must be finite and positive.")
    dI_mag = V_on * t_on_s / (L_m if ramp_inductance_H is None else ramp_inductance_H)

    solved_R, fields = turn_dcr_fdm(d, stack.cu_weight, temp_C, return_fields=True)
    if R_turn_dc is None:
        R_turn_dc = solved_R
    Kpk_per_A = float(np.nanmax(fields["K"]) / fields["V_total_current"])
    t_cu = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0
    w_tr = d.r_out_win - d.r_in_win

    duty = t_on_s * f_sw_hz
    turns = {w.name: w.turns for w in plan.windings}
    dc = winding_dcr(d, plan, stack, temp_C, R_turn=R_turn_dc)
    wave = {"shape": shape, "requested": waveform, "notes": [], "mismatch": [],
            "mismatch_short": [], "ac_resolved": 1.0, "P_rest_W": 0.0}
    if shape == "sine":
        currents = {w.name: I_rms.get(w.name, 0.0) * (1 if w.role == "primary" else -1)
                    for w in plan.windings}
        ac = ac_resistance(d, plan, stack, f_sw_hz, temp_C, core=core,
                           winding_currents=currents, R_turn_dc=R_turn_dc,
                           gap_mm=gap_mm, t_adh_um=t_adh_um, mat=mat,
                           pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                           mmf_return=mmf_return)
        net_ac = abs(sum(turns[n] * i for n, i in currents.items()))
        loss = {w.name: {"I_dc": 0.0, "I_ac_rms": I_rms.get(w.name, 0.0), "P_dc_W": 0.0,
                         "P_ac_1d_W": ac["windings"][w.name]["P_cu_W"],
                         "R_ac_eff_ohm": ac["windings"][w.name]["R_ac"],
                         "ac_resolved": 1.0, "P_ac_rest_1d_W": 0.0,
                         "circulating_risk": ac["windings"][w.name].get("circulating_risk")}
                for w in plan.windings}
        wave.update(text="the whole RMS as a sine at the switching frequency, "
                         "secondaries against primaries",
                    mode="sine", harmonics=1, f_top_hz=f_sw_hz, segments=None)
        net_dc, returned = 0.0, ac["mmf_return"]
    else:
        ideal = ideal_winding_waveforms(plan, shape, duty, I_rms, dI_mag)
        got = copper_loss_waveforms(d, plan, stack, f_sw_hz, ideal["segments"], temp_C,
                                    core=core, harmonics=harmonics, R_turn_dc=R_turn_dc,
                                    gap_mm=gap_mm, t_adh_um=t_adh_um, mat=mat,
                                    pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                                    mmf_return=mmf_return)
        # paralleled sheets at different MMF positions: as the AC resistance window sees them
        risk = ac_resistance(d, plan, stack, f_sw_hz, temp_C, core=core,
                             R_turn_dc=R_turn_dc, gap_mm=gap_mm, t_adh_um=t_adh_um, mat=mat,
                             pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                             mmf_return=mmf_return)["windings"]
        loss = {n: {"I_dc": v["I_dc"], "I_ac_rms": v["I_ac_rms"], "P_dc_W": v["P_dc_W"],
                    "P_ac_1d_W": v["P_ac_W"], "R_ac_eff_ohm": v["R_ac_eff_ohm"],
                    "ac_resolved": v["ac_resolved"], "P_ac_rest_1d_W": v["P_ac_rest_W"],
                    "circulating_risk": risk[n].get("circulating_risk")}
                for n, v in got["windings"].items()}
        wave.update(text=ideal["text"], mode=ideal["mode"], notes=list(ideal["notes"]),
                    harmonics=got["harmonics"], f_top_hz=got["f_top_hz"],
                    segments=ideal["segments"], mismatch=list(ideal["mismatch"]),
                    mismatch_short=list(ideal["mismatch_short"]),
                    ac_resolved=got["ac_resolved"],
                    P_rest_W=got["P_ac_rest_W"] * acr_3d_factor)
        net_dc, net_ac, returned = got["net_dc_At"], got["net_ac_rms_At"], got["mmf_return"]
    closs = operating_core_loss(closs, wave, duty, V_on, reset_duty)
    via = None
    if d.via_drill_mm is not None:
        via = via_current_check(d, plan, stack, {w.name: I_rms.get(w.name, 0.0)
                                                 for w in plan.windings}, dT_C=via_dT_C)
    winds, P_cu, P_dc_sum, P_ac_sum = {}, 0.0, 0.0, 0.0
    for w in plan.windings:
        I = I_rms.get(w.name, 0.0)
        part = loss[w.name]
        # acr_3d_factor: field-solver or measured AC loss over the 1-D value
        # (slit/tab crowding and edge effects; 1.25 is the validated value for
        # the ER23 single-turn-per-layer transformer near 350 kHz). It belongs
        # to the AC part: the DC resistance is already the exact-shape solve.
        P_ac = part["P_ac_1d_W"] * acr_3d_factor
        P_w = part["P_dc_W"] + P_ac
        P_cu += P_w
        P_dc_sum += part["P_dc_W"]
        P_ac_sum += P_ac
        J_avg = I / (w_tr * t_cu * w.parallel)
        J_pk = Kpk_per_A * (I / w.parallel) / t_cu
        barrel = via["windings"][w.name] if via else None
        winds[w.name] = {
            "I_rms": I, "I_dc": part["I_dc"], "I_ac_rms": part["I_ac_rms"],
            "R_dc_ohm": dc["windings"][w.name]["R_total"],
            # The effective resistance in the results table must reproduce
            # the AC watts after the same user-entered multiplier.
            "R_ac_ohm": (part["R_ac_eff_ohm"] * acr_3d_factor
                         if part["R_ac_eff_ohm"] is not None else None),
            "P_dc_W": part["P_dc_W"], "P_ac_W": P_ac,
            "P_ac_rest_W": part["P_ac_rest_1d_W"] * acr_3d_factor,
            "P_cu_W": P_w, "ac_resolved": part["ac_resolved"],
            "J_avg_A_mm2": J_avg, "J_pk_A_mm2": J_pk,
            "J_ok": bool(J_pk <= J_limit_A_mm2),
            "via_A_per_barrel": barrel["I_per_barrel_A"] if barrel else None,
            "via_margin": barrel["margin"] if barrel else None,
            "via_ok": barrel["ok"] if barrel else None,
            "circulating_risk": part["circulating_risk"]}
    B_ok = bool(util < 1.0) if util is not None else None
    checks = [("Flux at the smallest core section", B_ok)]
    checks += [("%s foil current density" % n, w["J_ok"]) for n, w in winds.items()]
    checks += [("%s via barrels" % n, w["via_ok"]) for n, w in winds.items()]
    # The field a gap throws through the copper belongs to a field solve. With
    # the 3-D factor left at 1 nothing stands for it; with a factor entered,
    # the factor has to.
    fringe_field = bool((gap_mm > 0 or t_adh_um > 0) and net_ac > 1e-9 * max(1.0, sum(
        turns[n] * I_rms.get(n, 0.0) for n in turns)))
    fringe = fringe_field and abs(acr_3d_factor - 1.0) < 1e-12
    # v7.10.1: two things a pass has to rest on. The RMS currents have to be
    # able to do what the volt-seconds say (a mismatch fails), and the
    # harmonic sum has to hold the AC current (below WAVEFORM_RESOLVED_MIN
    # the copper loss is called a lower estimate).
    currents_ok = not wave["mismatch"]
    low = wave["ac_resolved"] < WAVEFORM_RESOLVED_MIN
    if low:
        wave["notes"].append(
            "The harmonics up to %s hold %.0f %% of the AC current squared. The rest is billed "
            "at the resistance of the top harmonics, where it only rises, so the copper loss "
            "is a lower estimate." % (_freq_text(wave["f_top_hz"]), 100 * wave["ac_resolved"]))
    return {"dB_mT": dB_mT, "B_start_mT": start, "B_end_mT": stop, "B_peak_mT": peak,
            "B_peak_min_mT": peak_min, "A_min_mm2": A_min, "A_e_mm2": core.A_e_mm2,
            "flux_basis": basis, "B_limit_mT": B_lim, "B_utilization": util,
            "B_ok": B_ok, "flux_note": flux_note,
            "net_MMF_At": net_dc if shape != "sine" else net_ac,
            "net_dc_At": net_dc, "net_ac_rms_At": net_ac,
            "gap_fringe_excluded": fringe,
            "gap_fringe_in_factor": fringe_field and not fringe,
            "mmf_return": returned,
            "waveform": wave, "driven": wp.name, "duty": duty,
            "dI_mag_A": dI_mag, "L_m_H": L_m,
            **({"ramp_inductance_H": ramp_inductance_H} if ramp_inductance_H is not None else {}),
            "A_L_nH": A_Lg, "core_loss": closs, "P_cu_W": P_cu,
            "P_cu_dc_W": P_dc_sum, "P_cu_ac_W": P_ac_sum,
            "acr_3d_factor": acr_3d_factor,
            "P_total_W": P_cu + closs["P_W"] if closs["P_W"] is not None else None,
            "windings": winds, "via": via, "checks": checks,
            "currents_ok": currents_ok, "copper_lower_estimate": low,
            "J_limit_A_mm2": J_limit_A_mm2, "temp_C": temp_C,
            "f_sw_hz": f_sw_hz, "gap_mm": gap_mm}


def render_op_fig(fig, d: Derived, plan: WindingPlan, stack: Stackup,
                  core: CoreDims, material_name: str, mat: dict,
                  V_on: float, t_on_s: float, f_sw_hz: float,
                  I_rms: dict, temp_C: float = 100.0, gap_mm: float = 0.0,
                  J_limit_A_mm2: float = 30.0,
                  acr_3d_factor: float = 1.0,
                  t_adh_um: float = 0.0, B_start_mT: float = None,
                  waveform: str = "auto", harmonics: int = None,
                  pcb_bottom_clearance_mm: float = None, *,
                  reset_duty: float = None, ramp_inductance_H: float = None) -> dict:
    """STANDARD DELIVERABLE: operating-point verdict panel + loss split."""
    res = operating_point(d, plan, stack, core, mat, V_on, t_on_s,
                          f_sw_hz, I_rms, temp_C, gap_mm, J_limit_A_mm2,
                          acr_3d_factor=acr_3d_factor, t_adh_um=t_adh_um, B_start_mT=B_start_mT,
                          waveform=waveform, harmonics=harmonics,
                          pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                          reset_duty=reset_duty, ramp_inductance_H=ramp_inductance_H)
    ax1, ax2 = fig.subplots(1, 2, width_ratios=[3, 2])
    lines = [
        "%s   |   %.1f V on %s for %.3f µs at %.1f kHz"
        % (material_name, V_on, res["driven"], t_on_s * 1e6, f_sw_hz / 1e3),
        "",
        "FLUX AND INDUCTANCE",
        "Volt-second swing %.1f mT on A_e = %.1f mm². %s"
        % (res["dB_mT"], res["A_e_mm2"], res["flux_note"]),
    ]
    if res["B_peak_mT"] is not None:
        lines.append("On-pulse endpoints %+.1f to %+.1f mT, maximum magnitude %.1f mT"
                     % (res["B_start_mT"], res["B_end_mT"], res["B_peak_mT"]))
        if res["A_min_mm2"] < res["A_e_mm2"]:
            lines.append("At the smallest core section, A_min = %.1f mm²: %.1f mT. "
                         "The check uses this value."
                         % (res["A_min_mm2"], res["B_peak_min_mT"]))
    if res["B_limit_mT"] is not None:
        lines.append("Material reference %.1f mT at %g °C" % (res["B_limit_mT"], temp_C))
    if res["B_ok"] is not None:
        lines.append("On-pulse peak / material reference %.1f%%   %s"
                     % (100 * res["B_utilization"], "PASS" if res["B_ok"] else "FAIL"))
    lines.append("L = %.2f µH, A_L = %.1f nH/T², current swing = %.3f A"
                 % (res["L_m_H"] * 1e6, res["A_L_nH"], res["dI_mag_A"]))
    if ramp_inductance_H is not None:
        lines.append("Current ramp uses %.3f µH in place of catalog L." % (ramp_inductance_H * 1e6))
    closs = res["core_loss"]
    lines.extend(["", "CORE LOSS  ·  " + closs["method"]])
    if closs["P_W"] is None:
        lines.append(closs["note"])
    else:
        fit = closs["fit"]
        lines.append(closs["method_note"])
        if closs["igse_factor"] is not None:
            lines.append("Reset %.3g %% at %+.3g V. Dwell %.3g %%. Sine reference %.4f W."
                         % (100 * closs["reset_duty"], closs["reset_V"],
                            100 * closs["dwell_duty"], closs["sine_P_W"]))
        lines.append("Pv = %.1f kW/m³   P_core = %.3f W" % (closs["Pv_kW_m3"], closs["P_W"]))
        if "alpha" in fit:
            lines.append("α = %.3g   β = %.3g   %s"
                         % (fit["alpha"], fit["beta"], fit["source"]))
        elif fit.get("source"):
            lines.append(fit["source"])
        if closs.get("out_of_range") and "EXTRAPOLATED" not in fit.get("source",""):
            lines.append("Operating frequency is outside the source data range.")
        near = closs.get("near_join")
        if near:
            lines.append("%.0f kHz is within 10 %% of the %.0f kHz band join. The band %s it "
                         "gives %.1f kW/m³ here (×%.2f): the two laws do not meet."
                         % (f_sw_hz / 1e3, near["f_join_Hz"] / 1e3,
                            "below" if near["side"] == "above" else "above",
                            near["Pv_other_kW_m3"], near["ratio"]))
        if closs.get("B_out_of_range"):
            lines.append("AC flux amplitude is outside the source points (%g–%g mT)." % fit["B_range_mT"])
        if closs.get("T_out_of_range") and fit.get("T_ref_C") is None:
            lines.append("Temperature is outside the fitted loss range.")
        if fit.get("T_ref_C") is not None and fit["T_ref_C"] != temp_C:
            lines.append("Loss reference is at %g °C." % fit["T_ref_C"])
    wave = res["waveform"]
    lines.extend(["", "COPPER  ·  %s" % wave["text"]])
    if wave["shape"] == "sine":
        lines.append("One frequency: no DC part and no harmonics. 3-D factor %.2f." % acr_3d_factor)
    else:
        lines.append("DC part on the DC resistance. AC part: %d harmonics to %.1f MHz on the 1-D "
                     "layer model, × 3-D factor %.2f."
                     % (wave["harmonics"], wave["f_top_hz"] / 1e6, acr_3d_factor))
        # v7.10.1: what the sum holds, and what the current above it was billed
        lines.append("The harmonics hold %.2f %% of the AC current squared. The rest is billed at "
                     "the resistance of the top harmonics: %.4f W of the AC part."
                     % (100 * wave["ac_resolved"], wave["P_rest_W"]))
    if wave["mismatch"]:
        lines.append("CURRENTS AND VOLT-SECONDS DO NOT AGREE. No pass is given on these inputs.")
        lines.extend(wave["mismatch"])
    lines.extend(n for n in wave["notes"] if not n.startswith("The harmonics up to "))
    if res["copper_lower_estimate"]:
        lines.append("Below %.0f %% inside the sum the copper loss is a LOWER ESTIMATE: resistance "
                     "only rises above the top harmonic." % (100 * WAVEFORM_RESOLVED_MIN))
    lines.append("Parallel sheets share current equally. Net ampere-turns: DC %.3g, AC %.3g A·turn RMS."
                 % (res["net_dc_At"], res["net_ac_rms_At"]))
    if res["gap_fringe_excluded"]:
        lines.append("GAPPED CORE: the field the gap throws sideways through the copper is outside "
                     "the 1-D model.")
        lines.append("The AC loss is a lower bound until the 3-D factor carries a field-solver "
                     "or measured value.")
    elif res["gap_fringe_in_factor"]:
        lines.append("GAPPED CORE: the 1-D model leaves out the field the gap throws sideways "
                     "through the copper.")
        lines.append("The 3-D factor entered (%.2f) has to stand for it." % acr_3d_factor)
    for n, w in res["windings"].items():
        # v7.10.1: the DC part with its sign, secondaries against primaries
        lines.append("%s   %.3f A RMS: DC %s, AC %.3f   %.4f + %.4f = %.4f W"
                     % (n, w["I_rms"], ("%+.3f" % w["I_dc"]) if w["I_dc"] else "0.000",
                        w["I_ac_rms"], w["P_dc_W"], w["P_ac_W"], w["P_cu_W"]))
        lines.append("     J avg %.1f / peak %.1f A/mm²  %s%s"
                     % (w["J_avg_A_mm2"], w["J_pk_A_mm2"], "PASS" if w["J_ok"] else "FAIL",
                        "" if w["via_ok"] is None else
                        "   ·   via barrels %.2f A each, %.2f × the %g °C chart value  %s"
                        % (w["via_A_per_barrel"], 1.0 / w["via_margin"] if w["via_margin"] else 0.0,
                           res["via"]["dT_C"], "PASS" if w["via_ok"] else "FAIL")))
        if w["circulating_risk"]:
            lines.append(w["circulating_risk"])
    lines.append("J limit %.1f A/mm². Peak is local DC sheet crowding at entered RMS." % J_limit_A_mm2)
    lines.append("Copper %.4f W (DC %.4f + AC %.4f)   |   %s"
                 % (res["P_cu_W"], res["P_cu_dc_W"], res["P_cu_ac_W"],
                    ("Modeled sum %.3f W" % res["P_total_W"] if res["P_total_W"] is not None
                     else "Total unavailable without core loss")))
    ax1.axis("off")
    ax1.text(0.02, 0.98, "\n".join(lines), va="top", ha="left", fontsize=9,
             family="monospace", transform=ax1.transAxes)
    labels = list(res["windings"])
    vals = [w["P_cu_W"] for w in res["windings"].values()]
    colors = [winding_colors(plan)[name] for name in labels]
    if closs["P_W"] is not None:
        labels.append("core")
        vals.append(closs["P_W"])
        colors.append("#606060")
    ax2.bar(labels, vals, color=colors)
    ax2.set_ylabel("loss (W)")
    ax2.set_title("Modeled copper and core loss", fontsize=10)
    ax2.grid(True, axis="y", lw=0.3, alpha=0.4)
    fig.suptitle("Operating-point check - flux, core loss, copper loss, "
                 "current density", fontsize=10)
    return res


def export_q3d_script(path: str, d: Derived, plan: WindingPlan,
                      stack: Stackup, pcb_margin: float = 1.5,
                      decimate: int = 4, core: CoreDims = None,
                      gap_mm: float = 0.0, adaptive_freq_hz: float = 350e3,
                      include_core: bool = True, mat: dict = None,
                      material_grade: str = None,
                      core_conductivity_S_m: float = 0.0,
                      t_adh_um: float = 0.0,
                      pcb_bottom_clearance_mm: float = None,
                      temp_C: float = 20.0,
                      layers_as_nets: bool = False) -> str:
    """Ansys Q3D Extractor build script (Tools -> Run Script).

    Same verified geometry as the Maxwell export, transformed for Q3D:
      - NO loop-closing jumpers: Q3D uses OPEN conductor nets
      - 1 mm terminal PINS extending each terminal via above and below
        the board; AutoIdentifyNets + one Source (IN, top pin face) and
        one Sink (OUT, top pin face) per winding, faces by coordinates
      - a Matrix setup with Cap + AC RL + DC RL enabled at adaptive_freq,
        with the Q3D magnetic-material recommendations applied: >= 5
        inductance passes (AC and DC RL), Uniform Current terminals, and
        length-based mesh seeding on the core halves

    WHAT Q3D VALIDATES:
      - DC R      <-> winding_dcr (should match closely)
      - AC R(f)   <-> ac_open_r_matrix (open-net convention). The core
                      is exported NON-conducting by default
                      (core_conductivity_S_m=0): a conductive core turns
                      the open-net magnetizing flux (~300 mT/A, ungapped
                      mu_e) into a large eddy-loss term scaling as Ni*Nj
                      that swamps the copper values by ~10x (observed on
                      hardware-config runs). Set core_conductivity_S_m =
                      1/rho only for winding-to-core capacitance studies
                      or core-eddy curiosity - not for copper validation.
      - C matrix  <-> winding_capacitances; the semi-conductive ferrite
                      appears as a floating body and adds the
                      winding-to-core terms our estimate excludes
                      (set include_core=False to compare like-for-like)
      - leakage   <-> short-circuit inductance from a mu_r = 1 run
      - L matrix / k: per Ansys support, Q3D's quasi-static solvers DO
        account for material permeability (linear only - no saturation,
        no core loss). This was not independently confirmed in official
        Technical Notes, so the generated script includes a 5-minute A/B
        verification recipe; if your install passes it, the cored L
        matrix and k are comparable to coupling()'s A_L-anchored values.
        Pass mat= to build the core with mu_r = mu_e for exactly that.
    Terminal/net naming conventions vary slightly across Q3D versions; if
    AssignSource complains about the net name, re-pick the two printed
    faces by hand - the coordinates are in the comments.

    layers_as_nets=True (v7.9) writes the CAPACITANCE model instead: every
    copper layer is its own conductor and so its own net, named like its
    turn (P1_t1_L02). The via barrels are cut between the layers they join
    (via_barrel_spans), the core is a conductor that the solve leaves
    floating, there are no sources or sinks and the setup solves
    capacitance only. A winding kept as one net is one potential, so its
    matrix says nothing about the voltage along it; the layer matrix is
    what reduce_layer_capacitance() turns into the capacitors between the
    winding terminals. The companion file is
    <name>_expected_layer_matrix.txt: the same matrix as this toolkit
    estimates it, in the layout of a Q3D matrix export.
    core_conductivity_S_m is not used in this mode.
    """
    validate_export_names(plan)
    if material_grade is not None:
        _check_aedt_label(material_grade, "material")
    import os
    import tempfile
    from pathlib import Path

    if not np.isfinite(adaptive_freq_hz) or adaptive_freq_hz <= 0:
        raise ValueError("Adaptive frequency must be finite and positive")
    if not np.isfinite(core_conductivity_S_m) or core_conductivity_S_m < 0:
        raise ValueError("Core conductivity must be finite and nonnegative")
    with tempfile.TemporaryDirectory() as scratch:
        base = Path(scratch) / "base.py"
        export_maxwell_script(base, d, plan, stack, pcb_margin, decimate,
                              "planar_xfmr_q3d", core, gap_mm, mat,
                              material_grade, t_adh_um=t_adh_um, temp_C=temp_C,
                              pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                              **({"layer_bodies": True} if layers_as_nets else {}))
        src = base.read_text(encoding="utf-8")

    src = src.replace("# Ansys Maxwell 3D build script", "# Ansys Q3D Extractor build script", 1)
    src = src.replace(
        'oProject.InsertDesign("Maxwell 3D", "planar_xfmr_q3d", '
        '"Magnetostatic", "")',
        'oProject.InsertDesign("Q3D Extractor", "planar_xfmr_q3d", "", "")')
    # Q3D-specific core conductivity (default 0 = non-conducting):
    # a sigma = 1/rho core adds open-net magnetizing-flux eddy loss
    # ~Ni*Nj to the AC R matrix, ~10x the copper values, and makes the
    # balanced reduction an ill-conditioned difference of large numbers.
    src = re.sub(r'("permeability:=", "\d+", "conductivity:=", ")'
                 r'[0-9.eE+-]+(")',
                 lambda m2: m2.group(1) + "%.6g" % core_conductivity_S_m
                 + m2.group(2), src)
    # Keep generated guidance aligned with the Q3D overrides. The shared
    # template describes the magnetostatic model and its original material.
    if not include_core or layers_as_nets:
        usage = ("The layer model uses a conducting core for electrostatics."
                 if include_core else "The air-core model removes both ferrite bodies before setup.")
        src = re.sub(r"(?ms)^# Custom linear ferrite:.*?(?=^oDefinitionManager = )",
                     "# " + usage + "\n", src, count=1)
    else:
        src = re.sub(r"(?m)^# Conductivity: .*",
                     "# Q3D ferrite conductivity is %.6g S/m." % core_conductivity_S_m,
                     src, count=1)
    a = src.index("# === MAXWELL-EXCITATION-BEGIN ===")
    b = src.index("# === MAXWELL-EXCITATION-END ===")
    b += len("# === MAXWELL-EXCITATION-END ===")

    if core is None:
        core = CoreDims()
    placements, vias, meta = assemble_stack3d(d, plan, stack)
    if layers_as_nets:
        return _write_q3d_layer_script(path, src[:a], src[b:], d, plan, stack,
                                       placements, adaptive_freq_hz, include_core,
                                       core=core, t_adh_um=t_adh_um,
                                       pcb_bottom_clearance_mm=pcb_bottom_clearance_mm)
    Rv = meta["via_ring_r"]
    L = []
    w = L.append
    t_cu = CU_WEIGHTS_UM[stack.cu_weight] / 1000.0
    z_top = ((len(stack.layer_windings) - 1)     # v7.1.2: utilized layers
             * (t_cu + stack.dielectric_mm) + t_cu)
    rc = meta["via_cyl_r"]
    pin_h = 1.0
    w("# === Q3D NETS, TERMINALS AND SETUP ===")
    if mat is not None and include_core:
        w("# The exported ferrite has relative permittivity 1. Supply measured")
        w("# dielectric properties in AEDT for winding-to-core capacitance.")
    w("# excitation faces are the TOP pin faces (z = %.3f mm): "
      "IN = Source, OUT = Sink." % (z_top + pin_h))
    w("# The current-carrying top pins add ~2 x rho*1mm/(pi*rc^2) ~ 7 uohm")
    w("# and a small partial L per winding; bottom pins are floating stubs.")
    # terminal pins are created in the shared geometry (inherited from
    # the Maxwell generator); this tail only picks their TOP faces.
    if not include_core:
        w('oEditor.Delete(["NAME:Selections", "Selections:=", '
          '"CORE_TOP,CORE_BOT"])')
    w('oModule = oDesign.GetModule("BoundarySetup")')
    w("oModule.AutoIdentifyNets()")
    for wd in plan.windings:
        term = {v.kind: v for v in vias if v.winding == wd.name
                and v.kind in ("in", "out")}
        for kind, mod in (("in", "AssignSource"), ("out", "AssignSink")):
            v = term[kind]
            cx = Rv * np.cos(np.radians(v.angle_deg))
            cy = Rv * np.sin(np.radians(v.angle_deg))
            w("# %s terminal of %s: TOP pin face at (%.4f, %.4f, %.4f) mm"
              % (kind.upper(), wd.name, cx, cy, z_top + pin_h))
            w('fid = oEditor.GetFaceByPosition(["NAME:FaceParameters", '
              '"BodyName:=", "%s", "XPosition:=", "%.6fmm", '
              '"YPosition:=", "%.6fmm", "ZPosition:=", "%.6fmm"])'
              % (wd.name, cx, cy, z_top + pin_h))
            w('oModule.%s(["NAME:%s_%s", "Faces:=", [fid], '
              '"ParentBndID:=", "%s", "TerminalType:=", '
              '"UniformCurrent"])'
              % (mod, "Src" if kind == "in" else "Snk", wd.name, wd.name))
    # Ansys: "for magnetic materials solve for at least 5 inductance
    # passes" -> applied to AC RL and DC RL whenever the core is present;
    # plus length-based mesh seeding on the core (guarded, perf-only)
    min_rl = 5 if include_core else 2
    w('oAnalysis = oDesign.GetModule("AnalysisSetup")')
    w('oAnalysis.InsertSetup("Matrix", ["NAME:Setup1", '
      '"AdaptiveFreq:=", "%gHz", "SaveFields:=", False, "Enabled:=", True,'
      % adaptive_freq_hz)
    w('    ["NAME:Cap", "MaxPass:=", 15, "MinPass:=", 2, '
      '"MinConvPass:=", 2, "PerError:=", 0.5, "PerRefine:=", 30, '
      '"AutoIncreaseSolutionOrder:=", True, "SolutionOrder:=", "High", '
      '"Solver Type:=", "Iterative"],')
    w('    ["NAME:AC", "MaxPass:=", 15, "MinPass:=", %d, '
      '"MinConvPass:=", 2, "PerError:=", 0.5, "PerRefine:=", 30],' % min_rl)
    w('    ["NAME:DC", ["NAME:Cond", "MaxPass:=", 15, "MinPass:=", %d, '
      '"MinConvPass:=", 2, "PerError:=", 0.5, "PerRefine:=", 30], '
      '["NAME:Mult", "MaxPass:=", 1, "MinPass:=", 1, "MinConvPass:=", 1, '
      '"PerError:=", 1, "PerRefine:=", 30], "Solution Order:=", "Normal"]])'
      % min_rl)
    if include_core:
        w("# length-based mesh seeding on the magnetic cores (Q3D solver")
        w("# recommendation). UNIQUE name per half - a shared name raises")
        w("# 'Duplicate mesh operation name'. Placed after the setup so a")
        w("# macro-level error here costs nothing but Save/STEP; manual")
        w("# fallback: Mesh > Length Based Refinement on each core half.")
        w('oMesh = oDesign.GetModule("MeshSetup")')
        for _half in ("TOP", "BOT"):
            w("try:")
            w('    oMesh.AssignLengthOp(["NAME:CoreLength_%s", '
              '"RefineInside:=", True, "Enabled:=", True, "Objects:=", '
              '["CORE_%s"], "RestrictElem:=", False, "NumMaxElem:=", '
              '"1000", "RestrictLength:=", True, "MaxLength:=", "2mm"])'
              % (_half, _half))
            w("except Exception:")
            w("    pass")
    if include_core:
        w("# Check how the installed solver treats magnetic materials by comparing")
        w("# DC inductance here and with the same geometry at mu_r = 1.")
        w("# The reference assumes linear permeability and excludes core loss.")
    else:
        w("# This is an air-core solve. Its inductance excludes the ferrite.")

    dest = Path(path)
    has_reference = mat is not None and len(plan.windings) >= 2
    if has_reference:
        w("# Analytic reference for this export: " + dest.stem + "_expected_matrices.txt")
    else:
        w("# This export has no matrix reference file. Any older sibling reference belongs to a different model.")
    tail = src[b:].replace("# Model is solve-ready: cores, region, 1A excitations, matrix and\n"
                           "# setup are all created above.",
                           "# The Q3D sources, sinks and matrix setup are defined above.")
    out = src[:a] + "\n".join(L) + tail
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        script = Path(scratch) / "build.py"
        script.write_text(out, encoding="utf-8")
        if has_reference:
            report = Path(scratch) / "matrix.txt"
            try:
                write_q3d_expected_matrices(
                    report, d, plan, stack, mat, gap_mm=gap_mm,
                    f_hz=adaptive_freq_hz, temp_C=temp_C, core=core,
                    t_adh_um=t_adh_um,
                    pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                    include_core=include_core)
            except (ValueError, ArithmeticError, RuntimeError, ImportError, np.linalg.LinAlgError) as exc:
                # v7.9.1: the model script does not depend on the analytic
                # reference. Keep the export and say what is missing.
                report.write_text(_SIDECAR_FAILED % exc, encoding="utf-8")
            os.replace(report, dest.with_name(dest.stem + "_expected_matrices.txt"))
        os.replace(script, dest)
    return path


_SIDECAR_FAILED = ("The analytic reference could not be calculated for this design:\n"
                   "  %s\n"
                   "The model script written beside this file is complete and does not\n"
                   "depend on it.\n")


def _write_q3d_layer_script(path, head, tail, d, plan, stack, placements,
                            adaptive_freq_hz, include_core, core=None,
                            pcb_bottom_clearance_mm=None, t_adh_um=0.0) -> str:
    """Finish the one-net-per-layer Q3D script: nets, capacitance-only
    setup, and the expected layer matrix beside it."""
    import os
    import tempfile
    from pathlib import Path

    nets = [layer_net_name(pl) for pl in sorted(placements, key=lambda q: q.layer)]
    dest = Path(path)
    expected = dest.stem + "_expected_layer_matrix.txt"
    L = []
    w = L.append
    w("# === Q3D NETS AND SETUP: ONE NET PER COPPER LAYER, CAPACITANCE ONLY ===")
    w("# A winding kept as one net is one potential: its matrix cannot show")
    w("# the voltage along the winding. Here every layer is its own net, so")
    w("# the matrix holds the capacitance between every two layers, and the")
    w("# toolkit reduces it to the capacitors between the winding terminals.")
    w("# NET CHECK before trusting the result - %d copper nets%s:"
      % (len(nets), " plus the core" if include_core else ""))
    for k in range(0, len(nets), 6):
        w("#   " + "  ".join(nets[k:k + 6]))
    if include_core:
        w("#   CORE_TOP / CORE_BOT: one net when the two halves touch, two when")
        w("#   a bondline separates them. Leave it a signal net: it floats.")
    w("# Fewer copper nets than that means two layers still touch somewhere;")
    w("# more means a piece of barrel or a pin did not join its layer.")
    w("# No sources or sinks: a capacitance solve needs none. If Q3D asks for")
    w("# them, an RL solve is switched on in the setup - switch it off.")
    if not include_core:
        w('oEditor.Delete(["NAME:Selections", "Selections:=", '
          '"CORE_TOP,CORE_BOT"])')
    w('oModule = oDesign.GetModule("BoundarySetup")')
    w("oModule.AutoIdentifyNets()")
    w('oAnalysis = oDesign.GetModule("AnalysisSetup")')
    w('oAnalysis.InsertSetup("Matrix", ["NAME:Setup1", '
      '"AdaptiveFreq:=", "%gHz", "SaveFields:=", False, "Enabled:=", True,'
      % adaptive_freq_hz)
    w('    ["NAME:Cap", "MaxPass:=", 15, "MinPass:=", 2, '
      '"MinConvPass:=", 2, "PerError:=", 0.5, "PerRefine:=", 30, '
      '"AutoIncreaseSolutionOrder:=", True, "SolutionOrder:=", "High", '
      '"Solver Type:=", "Iterative"]])')
    w("# AFTER THE SOLVE: Results > Solution Data > Matrix, capacitance, the")
    w("# Maxwell form of the matrix (not the SPICE form), Export Matrix to a")
    w("# text file. Add a chassis plate as a ground net first if you want the")
    w("# winding-to-chassis terms; the toolkit reads a ground net as the")
    w("# reference. Then, in Planar Magnetics Studio: Design review > Export >")
    w("# Read Q3D layer matrix, or reduce_q3d_layer_matrix() in a script.")
    w("# The same export from the AEDT command window (not run by the toolkit;")
    w("# if the call differs on your version, use the menu):")
    w('#   oDesign.ExportMatrixData("C:/path/layer_matrix.txt", "C", "", '
      '"Setup1:LastAdaptive", "Original", "ohm", "nH", "pF", "mSie", %g, '
      '"Maxwell", 0, False)' % adaptive_freq_hz)
    w("# Toolkit estimate of this matrix, same layout: " + expected)
    # the shared closing comment speaks of excitations; this build has none
    ready = ("# Model is solve-ready: cores, region, 1A excitations, matrix and\n"
             "# setup are all created above.")
    if ready in tail:
        tail = tail.replace(ready, "# Model is ready to solve: conductors, nets and the capacitance\n"
                                   "# setup are created above.")
    out = head + "\n".join(L) + tail
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        script = Path(scratch) / "build.py"
        script.write_text(out, encoding="utf-8")
        report = Path(scratch) / "matrix.txt"
        try:
            write_q3d_expected_layer_matrix(
                report, d, plan, stack, core=core, t_adh_um=t_adh_um,
                pcb_bottom_clearance_mm=pcb_bottom_clearance_mm, core_net=include_core)
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as exc:
            report.write_text(_SIDECAR_FAILED % exc, encoding="utf-8")
        os.replace(report, dest.with_name(expected))
        os.replace(script, dest)
    return path


def write_q3d_expected_matrices(txt_path: str, d: Derived,
                                plan: WindingPlan, stack: Stackup,
                                mat: dict, gap_mm: float = 0.0,
                                f_hz: float = 350e3, temp_C: float = 20.0,
                                core: CoreDims = None,
                                t_adh_um: float = 0.0,
                                pcb_bottom_clearance_mm: float = None,
                                include_core: bool = True) -> str:
    """Analytic expectations formatted like Q3D's result matrices (CG,
    DC RL, AC RL) so the comparison is cell-by-cell. Any winding count.

    Written automatically next to the Q3D script by export_q3d_script.

    The 2D copper model uses the nominal physical assembly of the export.
    For an omitted core, use that air-core field solve for both R and L.
    With a core, the L target uses the separate magnetic-circuit model.
    """
    ws = plan.windings
    names = [w.name for w in ws]
    k = len(names)
    if k < 2:
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("expected-matrices report needs at least two "
                    "windings\n")
        return txt_path
    R_turn = turn_dcr_fdm(d, stack.cu_weight, temp_C)
    dc = winding_dcr(d, plan, stack, temp_C, R_turn=R_turn)
    # v7.9.1: the sidecar is compared with the solve of the exported model,
    # whose faces touch wherever no gap or bondline is drawn: mating="ideal".
    cap = winding_capacitances(d, plan, stack)
    Rdc = np.diag([dc["windings"][n]["R_total"] * 1e3 for n in names])
    field_mat = mat if include_core else {"mu_i": 1.0, "mu_e": 1.0, "A_L_model": "mu_i_chain"}
    orm = ac_open_r_matrix(
        d, plan, stack, f_hz, temp_C, core=core, R_turn_dc=R_turn, gap_mm=gap_mm,
        t_adh_um=t_adh_um, mat=field_mat, pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
        solver="2d")
    Ro = np.array(orm["R_ohm"]) * 1e3
    if include_core:
        A_L_model = resolve_A_L_nH(mat, core or CoreDims(), gap_mm, t_adh_um, mating="ideal")
        cp = coupling(d, plan, stack, A_L_nH=A_L_model, gap_mm=0.0, core=core)
        inductance, coupling_factors = cp["L_H"], cp["k_matrix"]
        source = ("mu_i chain" if mat.get("A_L_model") == "mu_i_chain"
                  else (mat.get("A_L0_source") or "material")[:9])
        assembly = "A_L(g,t)=%.0f nH [%s], gap=%g mm, t_adh=%g um" % (
            A_L_model, source, gap_mm, t_adh_um)
    else:
        inductance = np.asarray(orm["L_field_H"])
        self_l = np.diag(inductance)
        if not np.all(np.isfinite(inductance)) or np.any(self_l <= 0):
            raise ValueError("Air-core inductance requires a positive self-inductance at each port.")
        coupling_factors = inductance / np.sqrt(np.outer(self_l, self_l))
        assembly = "air core, relative permeability 1"

    def matrix(title, unit, M, fmt="%11.4f"):
        M = np.asarray(M, dtype=float)
        head = "%14s " % "" + " ".join("%11s" % n for n in names)
        rows = ["%14s " % names[i]
                + " ".join(fmt % M[i][j] for j in range(k))
                for i in range(k)]
        return "%s (%s)\n%s\n%s\n" % (title, unit, head,
                                        "\n".join(rows))

    # inter-winding capacitance: the estimate resolves adjacent-interface
    # coupling, reported here as the lumped pair value on every pair
    Cm = np.zeros((k, k))
    pair_C = cap["C_pairs_pF"]
    for i in range(k):
        for j in range(i):
            pair = tuple(sorted((names[i], names[j])))
            Cm[i, j] = Cm[j, i] = pair_C.get(pair, 0.0)

    L = []
    L.append("ANALYTIC EXPECTATIONS IN Q3D MATRIX FORMAT")
    L.append("stack: %d layers, %s, %g mm diel (er=%g)  |  %s  |  %.0f kHz, %.0f C"
             % (len(stack.layer_windings), stack.cu_weight,
                stack.dielectric_mm, stack.er, assembly, f_hz / 1e3, temp_C))
    if include_core:
        A_L_design = resolve_A_L_nH(mat, core or CoreDims(), gap_mm, t_adh_um)
        if abs(A_L_design / A_L_model - 1.0) > 1e-9:
            L.append("A_L here is for the assembly as drawn. The app's"
                     " design value is the catalog A_L, %.0f nH." % A_L_design)
    L.append("windings: " + ",  ".join(
        "%s = %dT x %dp (%s)" % (w.name, w.turns, w.parallel, w.role)
        for w in ws))
    L.append("=" * 62)
    L.append(matrix("Capacitance Matrix, Spice (lumped) form", "pF", Cm))
    L.append("  diagonal = net-to-ground lumped C (no ground/core net in")
    L.append("  this estimate -> 0); off-diagonal = net-to-net lumped C.")
    if k > 2:
        L.append("  Only facing winding layers contribute to this estimate.")
        L.append("  A zero pair omits fringing and other non-adjacent coupling.")
    L.append("")
    L.append(matrix("Capacitance Matrix, Maxwell form (Q3D default view)",
                    "pF", np.diag(Cm.sum(axis=1)) - Cm))
    if include_core:
        L.append("  A conductive core may add core nets to Q3D's capacitance matrix.")
    L.append("")
    L.append(matrix("DC R Matrix", "mohm", Rdc))
    L.append("")
    c = balance_vector(plan)
    L.append(matrix("AC R Matrix @ %.0f kHz (Q3D convention: other nets "
                    "OPEN)" % (f_hz / 1e3), "mohm", Ro))
    L.append("  All other winding currents are zero for each open-net excitation.")
    L.append("  Winding copper from the 2D field model with solved parallel currents.")
    L.append("  " + ("Uses the physical ferrite, center-post gap and adhesive as drawn."
                        if include_core else "The exported model and winding-loss reference use an air core."))
    L.append("  Design current vector c = (%s), relative to the primary current."
             % ", ".join("%.4g" % v for v in c))
    losses = matrix_copper_loss(orm, dict(zip(names, c)))
    regional_mohm = 1e3 * sum(row["P_W"] for row in losses["windings"].values())
    L.append("  c'Rc = %.4f mohm. Sum of regional copper losses at 1 A RMS reference = %.4f mW."
             % (float(c @ Ro @ c), regional_mohm))
    label = "analytic cored assembly" if include_core else "2D air-core winding loops"
    L.append(matrix("AC L Matrix (%s)" % label, "uH", inductance * 1e6,
                    fmt="%11.4f" if include_core else "%11.7f"))
    L.append(matrix("AC Coupling Coefficient Matrix", "-",
                    coupling_factors, fmt="%11.6f"))
    L.append("=" * 62)
    L.append("comparison notes:")
    L.append(" - AC R includes foil-width eddy currents and redistribution between parallel sheets.")
    L.append(" - Studio estimates loop inductances. Q3D open-path partial inductances")
    L.append("   depend on the chosen return path, especially for an air core.")
    if include_core:
        L.append(" - The cored L estimate omits frequency-dependent flux redistribution.")
        for i in range(k):
            for j in range(i + 1, k):
                L.append("     k(%s,%s) = %.6f   L_lk = %.1f nH"
                         % (names[i], names[j], cp["k_matrix"][i][j],
                            cp["leakage_pairs_H"].get(
                                (names[i], names[j]), 0.0) * 1e9))
    L.append(" - The analytical R and L matrices exclude the terminal pins.")
    L.append(" - Azimuthal crowding at terminals and slits is outside the axisymmetric AC model.")
    if include_core:
        L.append("   A fitted rank-one residual in decompose_q3d_acr(solver='2d') cancels when")
        L.append("   the current vector exactly balances total ampere-turns.")
        L.append(" - Core conductivity can add eddy loss. Use zero to compare copper alone.")
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    return txt_path


def ac_open_r_matrix(d: Derived, plan: WindingPlan, stack: Stackup,
                     f_hz: float, temp_C: float = 20.0,
                     core: CoreDims = None,
                     R_turn_dc: float = None, gap_mm: float = None,
                     t_adh_um: float = 0.0, mat: dict = None,
                     pcb_bottom_clearance_mm: float = None,
                     mmf_return="core", mating: str = "catalog", *, solver=None, mesh="standard") -> dict:
    """Open-port copper resistance at the Studio IN terminals, in ohms.

    Equivalent to ac_resistance_matrix with the same field or layer options.
    """
    return ac_resistance_matrix(d, plan, stack, f_hz, temp_C, core=core,
                                R_turn_dc=R_turn_dc, gap_mm=gap_mm, t_adh_um=t_adh_um,
                                mat=mat, pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                                mmf_return=mmf_return, mating=mating, solver=solver, mesh=mesh)


def balance_vector(plan: WindingPlan,
                   winding_currents: dict = None) -> np.ndarray:
    """Per-turn current vector used to reduce an open-net matrix to the
    balanced (operational) condition. Defaults to
    default_winding_currents(), i.e. primaries +1 and the secondaries
    sharing -sum(Np)/sum(Ns)."""
    cur = winding_currents or default_winding_currents(plan)
    return np.array([cur[w.name] for w in plan.windings], dtype=float)


def decompose_q3d_acr(R_meas_mohm, d: Derived, plan: WindingPlan,
                      stack: Stackup, f_hz: float, temp_C: float = 20.0,
                      core: CoreDims = None,
                      winding_currents: dict = None, gap_mm: float = None,
                      t_adh_um: float = 0.0, mat: dict = None,
                      pcb_bottom_clearance_mm: float = None,
                      mmf_return="core", *, solver="1d") -> dict:
    """Interpret a measured Q3D AC R matrix (NxN, mohm, open-net
    convention) for a cored transformer.

    Project the difference between the measured and modeled matrices onto
    N*N^T and report the remaining residual. This is a diagnostic projection,
    not an identification of a physical loss mechanism. A balanced current
    vector cancels the rank-one term. The default 1D reference preserves
    historical decompositions. solver='2d' compares with the current cored
    Q3D export reference and uses the solver-neutral result keys.
    """
    ws = plan.windings
    if len(ws) < 2:
        raise ValueError("decompose_q3d_acr(): at least two windings")
    Q = np.asarray(R_meas_mohm, dtype=float)
    k = len(ws)
    if Q.shape != (k, k):
        raise ValueError("decompose_q3d_acr(): expected a %dx%d matrix "
                         "for %d windings, got %s"
                         % (k, k, k, "x".join(str(v) for v in Q.shape)))
    orm = ac_open_r_matrix(d, plan, stack, f_hz, temp_C, core=core, gap_mm=gap_mm,
                           t_adh_um=t_adh_um, mat=mat,
                           pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                           mmf_return=mmf_return, mating="ideal", solver=solver)
    Rcu = np.array(orm["R_ohm"]) * 1e3
    N = np.array([float(w.turns) for w in ws])
    NN = np.outer(N, N)
    Dm = Q - Rcu
    alpha = float(np.sum(Dm * NN) / np.sum(NN * NN))
    fit = alpha * NN
    c = balance_vector(plan, winding_currents)
    bal = lambda M: float(c @ np.asarray(M) @ c)
    result = {"names": tuple(w.name for w in ws), "solver": solver,
            "alpha_mohm_per_turn2": alpha, "flux_term_mohm": fit,
            "residual_mohm": Dm - fit, "copper_implied_mohm": Q - fit,
            "copper_model_mohm": Rcu, "balanced_measured_mohm": bal(Q),
            "balanced_model_mohm": bal(Rcu), "balance_vector": c,
            "n": (N[0] / N[1]) if k == 2 else None,
            "flux_term_cancels": float(abs(c @ N))}
    if solver == "1d":
        result.update(copper_1d_mohm=Rcu, balanced_1d_mohm=bal(Rcu))
    return result


def _load_of(I_load_A, name: str) -> float:
    """Per-secondary load current: a scalar applies to every output, a
    dict {winding name: amps} sets them individually."""
    if isinstance(I_load_A, dict):
        if name not in I_load_A:
            raise ValueError("I_load_A dict is missing winding '%s'" % name)
        return float(I_load_A[name])
    return float(I_load_A)


def maxwell_group_names(plan: WindingPlan) -> dict:
    """Winding-group names used in the Maxwell eddy design.

    One primary -> "pri"; one secondary -> "sec" (the names in the
    recorded AEDT session, kept so results compare directly with the
    v6.3 runs). Two of a role -> "pri1"/"pri2", "sec1"/"sec2".
    """
    out = {}
    for role, stem in (("primary", "pri"), ("secondary", "sec")):
        wl = plan.of_role(role)
        for i, w in enumerate(wl):
            out[w.name] = stem if len(wl) == 1 else "%s%d" % (stem, i + 1)
    return out


def maxwell_drive_phases(d: Derived, plan: WindingPlan, stack: Stackup):
    """Circulation sense of each winding's terminal sheet in the Maxwell
    builds, and the source phase that makes the balanced current drive
    balanced (v7.10.1).

    The sheet is a +X rectangle swung onto the winding's region axis, so
    positive current runs counter-clockwise (+1) for an axis in the lower
    half of the ring and clockwise (-1) for one in the upper half. The
    first primary sets the reference; another primary gets 180 deg when
    its sheet circulates the other way, a secondary when its sheet
    circulates the same way. Returns (sense, phase_deg), both by name.
    """
    axes = assemble_stack3d(d, plan, stack)[2]["axes_deg"]
    sense = {w.name: (-1 if np.sin(np.radians(axes[w.name])) >= 0 else 1) for w in plan.windings}
    first = next(w for w in plan.windings if w.role == "primary")
    phase = {}
    for w in plan.windings:
        wanted = sense[first.name] if w.role == "primary" else -sense[first.name]
        phase[w.name] = 0 if sense[w.name] == wanted else 180
    return sense, phase


def maxwell_turns_vars(plan: WindingPlan) -> dict:
    """Local-variable name carrying each winding's turns in the AEDT
    design ("N_pri", "N_sec", "N_sec1", ...)."""
    return {n: "N_" + g for n, g in maxwell_group_names(plan).items()}


def maxwell_balanced_power_expression(plan, phase, peak):
    """0.5 I^T R I using real signed peak currents (phase 0 or 180 degrees)."""
    groups = maxwell_group_names(plan)
    primary_turns = sum(w.turns for w in plan.of_role("primary"))
    secondary_turns = sum(w.turns for w in plan.of_role("secondary"))
    currents = {}
    for w in plan.windings:
        amps = peak if w.role == "primary" else peak * primary_turns / secondary_turns
        currents[groups[w.name]] = amps if phase[w.name] == 0 else -amps
    # Use the signed matrix elements directly, including both cross terms.
    return "0.5*(" + "+".join("(%sA)*(%sA)*R(%s,%s)" % (format(ia, ".12g"), format(ib, ".12g"), a, b)
                               for a, ia in currents.items() for b, ib in currents.items()) + ")"


def _eddy_field_reference(d, plan, stack, core, field_mat, mat, gap_mm, t_adh_um,
                          clearance, f_hz, temp_C, drive, primary_amplitude, voltage,
                          loads, sense, groups):
    """Comments for comparison at the exported frequency and nominal excitation."""
    from planar_magnetics_fixture import closure_resistances, copper_loss_comparison

    names = [w.name for w in plan.windings]
    primary = plan.of_role("primary")[0]
    matrix = ac_resistance_matrix(d, plan, stack, f_hz, temp_C, core=core, mat=field_mat,
                                  gap_mm=gap_mm, t_adh_um=t_adh_um, pcb_bottom_clearance_mm=clearance,
                                  solver="2d", include_top_feed=True)
    board = matrix["maxwell_top_board"]
    meta = assemble_stack3d(d, plan, stack)[2]
    closures = closure_resistances(d, plan, meta, f_hz, temp_C)
    fixture = np.array([closures[n]["R_ohm"] for n in names])
    terminal_r = np.asarray(board["R_ohm"]) + np.diag(fixture)
    # Maxwell's positive reference follows each terminal sheet's normal.
    polarity = np.array([sense[n] for n in names])
    sheet_sign = np.outer(polarity, polarity)
    lines = ["# Studio 2D winding-only R at %g kHz and %g C, mOhm, in Maxwell sheet directions."
             % (f_hz/1e3, temp_C), "#   port order " + " ".join(groups[n] for n in names)]
    for n, row in zip(names, np.asarray(matrix["R_ohm"]) * sheet_sign):
        lines.append("#   %s  %s" % (groups[n], "  ".join("%.6f" % (v * 1000) for v in row)))
    lines.append("# Estimated copper R at Maxwell winding sheets, mOhm (top-fed board + jumper and pins).")
    for n, row in zip(names, terminal_r * sheet_sign):
        lines.append("#   fixture-port %s  %s" % (groups[n], "  ".join("%.6f" % (v * 1000) for v in row)))
    lines.append("# Estimated series R of the additional closure and pins, mOhm: " +
                 ", ".join("%s %.4f" % (n, r*1e3) for n, r in zip(names, fixture)))
    lines.append("# REGION AXES: " + ", ".join("%s = %.2f deg" % (n, meta["axes_deg"][n]) for n in names))
    if meta["axis_info"].get("secondary", {}).get("reason"):
        lines.append("#   axis note: " + meta["axis_info"]["secondary"]["reason"])
    if meta.get("via_clearance_mm") is not None:
        lines.append("#   worst foreign-via-to-copper clearance %.3f mm" % meta["via_clearance_mm"])
    if drive == "current":
        amps = default_winding_currents(plan)
        current = primary_amplitude * np.array([amps[n] for n in names])
    else:
        load = np.array([voltage * w.turns / (primary.turns*_load_of(loads, w.name))
                         if w.role == "secondary" else 0.0 for w in plan.windings])
        source = np.zeros(len(names))
        idx = names.index(primary.name)
        source[idx] = voltage

        def solve_voltage(al):
            if len(names) == 1:
                inductance = np.array([[al * 1e-9 * primary.turns**2]])
            else:
                inductance = np.asarray(coupling(d, plan, stack, A_L_nH=al, core=core)["L_H"])
            return np.linalg.solve(terminal_r + np.diag(load) + 2j*np.pi*f_hz*inductance, source)

        ideal = resolve_A_L_nH(mat, core, gap_mm, t_adh_um, mating="ideal")
        current = solve_voltage(ideal)
        catalog = resolve_A_L_nH(mat, core, gap_mm, t_adh_um)
        if catalog < ideal * (1 - 1e-9):
            lines.append("# These currents rest on A_L = %.0f nH: the core faces touching." % ideal)
            lines.append("# The catalog value of the mated set, %.0f nH, gives a different current; "
                         "on it I_%s ~ %.3f A pk." % (catalog, primary.name, abs(solve_voltage(catalog)[idx])))
        if d.via_drill_mm is not None:
            check = via_current_check(d, plan, stack, dict(zip(names, abs(current)/np.sqrt(2))))
            lines.append("# VIA CURRENT CHECK: chart %.2f A/barrel at dT=%g C."
                         % (check["I_chart_A"], check["dT_C"]))
            for name in names:
                v = check["windings"][name]
                lines.append("#   %s: %.2f A/barrel, margin %.2fx." % (name, v["I_per_barrel_A"], v["margin"]))

    # Port and layer phasors in the Studio basis; copper heat in the actual
    # region includes eddy current in that region from *all* port currents.
    heat = copper_loss_comparison(board, dict(zip(names, current/np.sqrt(2))), closures)
    lines.append("# Nominal currents and average PerWindingSolidLoss targets at the setup frequency.")
    lines.append("# Winding = top-fed PCB copper including terminal and link barrels. Fixture = jumper and top pins.")
    lines.append("# Closure magnetic energy, local junction spreading, and external proximity effects are omitted.")
    for n, i in zip(names, current):
        winding_w = heat["windings"][n]["P_pcb_W"]
        fixture_w = heat["windings"][n]["P_fixture_W"]
        lines.append("#   I_%s ~ %.3f A pk (%.3f A RMS)" % (n, abs(i), abs(i)/np.sqrt(2)))
        lines.append("#   P_cu_%s ~ %.6f mW winding + %.6f mW fixture = %.6f mW"
                     % (n, 1000*winding_w, 1000*fixture_w, 1000*(winding_w + fixture_w)))
    return lines


def _eddy_sweep_bands(start_hz, stop_hz, step_hz, band, span):
    """Count linear steps within the requested limits and sample the warnings.

    Use the decimal values sent to AEDT. Keep only nine display candidates
    and the far endpoint of each range, even for a very fine sweep. The two
    extremes suffice to find the largest log distance from the solve point.
    """
    from fractions import Fraction

    start, stop, step = (Fraction("%g" % f) for f in (start_hz, stop_hz, step_hz))
    count = 1 + (stop - start) // step

    def interval(bounds):
        # Half-open index ranges for inclusive frequency limits.
        low = -((start - Fraction(str(bounds[0]))) // step)
        high = 1 + (Fraction(str(bounds[1])) - start) // step
        return max(0, min(count, low)), max(0, min(count, high))

    def sample(*ranges):
        values = []
        for lo, hi in ranges:
            values.extend(float(start + step*i) for i in range(lo, min(hi, lo + 9)))
            if hi - lo > 9:
                values.append(float(start + step*(hi - 1)))
        return values

    a, b = interval(span)
    i, j = interval(band)
    return count, count - (j - i), sample((a, i), (j, b)), sample((0, a), (b, count))


def export_maxwell_eddy_script(path: str, d: Derived, plan: WindingPlan,
                               stack: Stackup, pcb_margin: float = 1.5,
                               decimate: int = 4, core: CoreDims = None,
                               gap_mm: float = 0.0, mat: dict = None,
                               material_grade: str = None,
                               f_hz: float = 350e3,
                               I_primary_A: float = 1.0,
                               drive: str = "voltage",
                               freq_dep_material: bool = True,
                               V_in_V: float = 20.0,
                               I_load_A=5.0,
                               sweep_start_hz: float = 50e3,
                               sweep_stop_hz: float = 950e3,
                               sweep_step_hz: float = 100e3,
                               t_adh_um: float = 0.0,
                               pcb_bottom_clearance_mm: float = None,
                               temp_C: float = 25.0, *,
                               terminal_mode: str = "jumper", short_pair=None,
                               match_jumper_barrels: bool = False) -> str:
    """Maxwell 3D EDDY CURRENT build script: the purpose-fit AC-loss
    validation for a cored transformer (per Ansys guidance, Maxwell -
    not Q3D - is the recommended tool for transformer analysis).

    terminal_mode="pad_port" exports one device-level matrix at f_hz and,
    for multiple windings, a direct short driven at I_primary_A peak.
    short_pair may be a (driven, shorted) pair of winding names. Set
    match_jumper_barrels=True for the barrel geometry of the jumper model
    when comparing fixtures. The default pad-port geometry uses PCB annular lands. This mode
    does not use the classic voltage/load or sweep settings. It requires
    HFSS 3D Layout and Maxwell AC Magnetic A-Phi in AEDT 2025 R2 or later.
    terminal_mode="transient_pad_port" uses the same pad geometry and drive
    cases with Maxwell Transient A-Phi in AEDT 2024 R2 or later. The script
    derives the frequency-dependent matrix from settled sinusoidal cycles.

    The default terminal_mode="jumper" uses the same geometry and closed-loop excitation topology as the
    magnetostatic export (jumper-closed loops with one internal sheet
    terminal each - the sanctioned method; nothing needs to touch the
    region wall), transformed to:
      - Solution type EddyCurrent at f_hz
      - BALANCED co-excitation baked in for ANY winding count: primary
        I_primary_A, each secondary I_primary_A*N_pri/N_sectot, so the
        solved fields are the operating condition - ampere-turn
        cancellation happens physically, no matrix reduction needed
        (sum(Ns_i*Is_i) = Np*Ip by construction). With two secondaries
        that is an EQUAL-PER-TURN split; pass I_load_A as a dict
        {name: amps} for the voltage-drive prediction to reflect the
        real per-output loading.
      - eddy effects enabled on the windings (guarded; ON is the solver
        default for conductors)
      - fields-calculator named expressions P_cu_<winding>
        (volume-integrated OhmicLoss per winding) with the analytic
        targets in comments
      - Winding groups ("pri"; "sec" with one secondary, "sec1"/"sec2"
        with two) driven through coil terminals on
        the excitation sheets, with turns as local variables so the
        secondary current stays parametric (I_sec = I_pri*N_pri/N_sec).
        A Winding group IS matrix-eligible even with IsSolid=True - so
        this ONE design gives the NxN R/L/CplCoef matrices AND true solid
        skin/proximity loss. (Only raw sheet AssignCurrent with
        IsSolid=True is rejected by the matrix setup.) Verified against
        a recorded AEDT 2024.2 session.
      - a frequency sweep plus four data-table reports (R, L, CplCoef,
        per-winding loss), so results populate without hand steps.
    """
    validate_export_names(plan)
    if material_grade is not None:
        _check_aedt_label(material_grade, "material")
    import tempfile
    from pathlib import Path

    if terminal_mode in ("pad_port", "transient_pad_port"):
        from planar_magnetics_pad_export import export_pad_port_script
        return export_pad_port_script(
            path, d, plan, stack, pcb_margin=pcb_margin, core=core,
            gap_mm=gap_mm, mat=mat, material_grade=material_grade,
            f_hz=f_hz, I_primary_A=I_primary_A, t_adh_um=t_adh_um,
            pcb_bottom_clearance_mm=pcb_bottom_clearance_mm, temp_C=temp_C,
            freq_dep_material=freq_dep_material, short_pair=short_pair,
            match_jumper_barrels=match_jumper_barrels, transient=terminal_mode == "transient_pad_port")
    if terminal_mode != "jumper":
        raise ValueError("Select 'jumper', 'pad_port' or 'transient_pad_port' for terminal_mode")
    if short_pair is not None:
        raise ValueError("short_pair applies to the pad-port export")
    if match_jumper_barrels:
        raise ValueError("match_jumper_barrels applies to the pad-port export")
    ws = plan.windings
    plan.validate()
    primaries = plan.of_role("primary")
    secs = plan.of_role("secondary")
    wp = primaries[0]
    if drive not in ("voltage", "current"):
        raise ValueError("Select voltage or current drive")
    if drive == "voltage" and len(primaries) > 1:
        raise ValueError("Voltage drive requires one driven primary. Select current drive for multiple primaries.")
    values = [f_hz, sweep_start_hz, sweep_stop_hz, sweep_step_hz]
    values += [V_in_V, *(_load_of(I_load_A, w.name) for w in secs)] if drive == "voltage" else [I_primary_A]
    if not np.isfinite(values).all() or min(values) <= 0:
        raise ValueError("Excitation and sweep values must be finite and positive")
    if sweep_stop_hz < sweep_start_hz:
        raise ValueError("Sweep stop must equal or exceed the start frequency")
    grp = maxwell_group_names(plan)
    core = core or CoreDims()
    with tempfile.TemporaryDirectory() as scratch:
        base = Path(scratch) / "base.py"
        export_maxwell_script(base, d, plan, stack, pcb_margin, decimate,
                              "planar_xfmr_eddy", core, gap_mm, mat,
                              material_grade, t_adh_um=t_adh_um, temp_C=temp_C,
                              pcb_bottom_clearance_mm=pcb_bottom_clearance_mm)
        src = base.read_text(encoding="utf-8")
    src = src.replace(
        'oProject.InsertDesign("Maxwell 3D", "planar_xfmr_eddy", '
        '"Magnetostatic", "")',
        'oProject.InsertDesign("Maxwell 3D", "planar_xfmr_eddy", '
        '"EddyCurrent", "")')

    # balanced excitation, any winding count
    ns_tot = sum(w.turns for w in secs)
    # SIGN CONVENTION (caught by measurement): the terminal sheets are
    # +X rectangles, but they sit on OPPOSITE sides of the ring - the
    # CCW tangent at 270 deg is +x while at 90 deg it is -x - so the
    # geometric references already encode opposite loop circulations.
    # EQUAL phases therefore give ampere-turn CANCELLATION; a 180 deg
    # offset gives aiding MMF (measured: +9 mW of fringe-field eddy loss
    # concentrated in the plate-adjacent outer layers). With the
    # secondaries BOTH in the top half their tangents agree with each
    # other, so all groups stay at 0 deg.
    #
    # v7.10.1: that holds for the axes the toolkit chooses, primaries in
    # the lower half and secondaries in the upper. An axis set by hand
    # (Winding.axis_deg) can put a secondary in the primary's half, and
    # two 0 deg drives then AID: +2 A·turn where the balanced set was
    # meant. The phase of every current source is therefore taken from
    # the circulation its own sheet stands for: 0 deg when that already
    # opposes (secondary) or follows (primary) the first primary, 180 deg
    # when it does not. On the toolkit's own axes every phase is 0 deg
    # and the script text is unchanged.
    sense, phase_deg = maxwell_drive_phases(d, plan, stack)

    # FREQUENCY-DEPENDENT CORE MATERIAL (recorded AEDT 2024.2 form).
    # The dataset carries the EFFECTIVE permeability mu_e(f), not the raw
    # material mu_r(f): our two core halves butt with no modelled gap, so
    # the ~3.5 um mating gap has to live in the material. At f = 0 this
    # reproduces the datasheet mu_e exactly, which preserves the
    # validated L_p agreement (64.94 uH measured vs 65.01 analytic).
    _act_ok = (mat is not None
               and material_grade in MATERIAL_LIBRARY
               and "loss_pts_100C" in mat and "mu" not in (mat or {}).get(
                   "_json", {}))
    if freq_dep_material and _act_ok:
        g = material_grade
        st = steinmetz_act(g, mat, True)
        L3 = ["# --- frequency-dependent mu_e(f) + Power Ferrite loss ---",
              "# mu_e(f) = 1/(1/mu_r(f) + g/l_e), g/l_e = %.4e fitted from"
              % mating_gap_ratio(mat),
              "# the datasheet (mu_i, mu_e) pair -> a %.2f um mating gap."
              % (mating_gap_ratio(mat) * (core.l_e_mm if core is not None
                                          else 26.6) * 1000.0),
              "# Steinmetz x/y are MEASURED ACT fits (x = %.3f replaces the"
              % st["x"],
              "# 2.5 this toolkit had to assume); cm re-anchored to the"
              "# material's own 100 C datasheet point.",
              'oProject.AddDataset(["NAME:$Mu_%s", ["NAME:Coordinates",' % g,
              '    ["NAME:DimUnits", "", ""],']
        pts = MATERIAL_LIBRARY[g]["mu"]
        for k, (f_pt, _mu) in enumerate(pts):
            L3.append('    ["NAME:Point", %.6g, %.4f]%s'
                      % (f_pt, mu_e_at(mat, g, f_pt),
                         "]])" if k == len(pts) - 1 else ","))
        L3.append('oProject.ChangeProperty(["NAME:AllTabs", '
                  '["NAME:ProjectVariableTab", ["NAME:PropServers", '
                  '"ProjectVariables"], ["NAME:NewProps",')
        for vn, vv in (("Cm_%s" % g, "%.6g" % st["cm"]),
                       ("x_%s" % g, "%.6g" % st["x"]),
                       ("y_%s" % g, "%.6g" % st["y"]),
                       ("density_%s" % g,
                        "%gkg_per_m3" % st["density_kg_m3"])):
            L3.append('    ["NAME:$%s", "PropType:=", "VariableProp", '
                      '"UserDef:=", True, "Value:=", "%s"],' % (vn, vv))
        L3[-1] = L3[-1][:-1] + "]]])"
        L3.append("oDefinitionManager = oProject.GetDefinitionManager()")
        L3.append('oDefinitionManager.EditMaterial("FERRITE_%s", '
                  '["NAME:FERRITE_%s", "CoordinateSystemType:=", '
                  '"Cartesian", "BulkOrSurfaceType:=", 1,' % (g, g))
        L3.append('    ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]],')
        L3.append('    "permittivity:=", "1", "permeability:=", '
                  '"pwl($Mu_%s,Freq)", "conductivity:=", "0",' % g)
        L3.append('    ["NAME:core_loss_type", "property_type:=", '
                  '"ChoiceProperty", "Choice:=", "Power Ferrite"],')
        L3.append('    "core_loss_cm:=", "$Cm_%s", "core_loss_x:=", '
                  '"$x_%s", "core_loss_y:=", "$y_%s", '
                  '"core_loss_kdc:=", "0", "mass_density:=", '
                  '"$density_%s", "core_loss_equiv_cut_depth:=", '
                  '"0.001meter"])' % (g, g, g, g))
        L3.append("")
        i_am = src.index("oDefinitionManager.AddMaterial([\"NAME:FERRITE_")
        i_ae = src.index("\n", src.index('"conductivity:="', i_am)) + 1
        src = src[:i_ae] + "\n".join(L3) + src[i_ae:]

    # JSON-MATERIAL CORE LOSS (Ferroxcube piecewise or generic
    # Steinmetz).  The frequency-dependent-mu_e path above only fires
    # for ACT materials in the in-code MATERIAL_LIBRARY; a material that
    # lives in the JSON library (e.g. 3C95) would otherwise reach the
    # solver with NO Power-Ferrite coefficients at all - the bug this
    # block fixes.  Maxwell's Power Ferrite model takes a SINGLE cm/x/y,
    # so we emit the band covering the solve frequency and FOLD THE
    # TEMPERATURE FACTOR into cm at the solution temperature (Maxwell
    # has no T term).  B is in tesla, f in Hz - the Ferroxcube form's
    # native units, so cm/x/y drop straight in.
    _emit_json_loss = (mat is not None and material_grade
                       and (mat.get("core_loss") or mat.get("loss_reference_points"))
                       and not (freq_dep_material and _act_ok))
    core_loss_enabled = bool(freq_dep_material and _act_ok)
    if _emit_json_loss:
        try:
            fit = steinmetz_fit(mat, f_hz, temp_C)
        except ValueError:
            fit = None
        cmxy = None
        if fit is not None:
            # Convert the model's anchor (kW/m³, Hz, mT) to the
            # Power Ferrite convention (W/m³, Hz, T).
            cm = (fit["Pv_ref_kW_m3"] * 1e3
                  / (fit["f_ref_hz"] ** fit["alpha"]
                     * (fit["B_ref_mT"] / 1e3) ** fit["beta"]))
            cmxy = (cm, fit["alpha"], fit["beta"],
                    fit.get("out_of_range", False) or fit.get("T_out_of_range", False),
                    fit["source"])
            core_loss_enabled = True
        dens = mat.get("density_kg_m3") or 4800.0
        # recompute the FEA permeability/conductivity the magnetostatic
        # builder used (they are local to that function; EditMaterial
        # must re-state them or they revert to defaults).
        _cond = (1.0 / mat["rho_ohm_m"]) if mat.get("rho_ohm_m") else \
            (mat.get("bulk_conductivity_S_m") or 0.0)
        _mu_fea = (mat["mu_i"] if mat.get("A_L_model") == "mu_i_chain"
                   else mat.get("mu_e", 1))
        g = material_grade.replace(" ", "_")
        L4 = ["# --- Power Ferrite core loss from the JSON material ---"]
        if cmxy is None:
            L4.append("# NOTE: material '%s' has no usable loss model; "
                      "core loss left UNSET." % material_grade)
        else:
            cm, xx, yy, oor, note = cmxy
            L4.append("# %s" % note)
            if oor:
                L4.append("# *** WARNING: %.0f kHz / %.0f C is outside the "
                          "material's tabulated range - extrapolated. ***"
                          % (f_hz / 1e3, temp_C))
            L4.append("# Pv[W/m3] = cm*f[Hz]^x*B[T]^y ; cm=%.6g x=%.4f "
                      "y=%.4f, mass_density=%.0f kg/m3" % (cm, xx, yy, dens))
            L4.append("oDefinitionManager = oProject.GetDefinitionManager()")
            # EditMaterial REPLACES the property set - any omitted
            # property reverts to its default (mu_r -> 1, sigma -> 0),
            # which silently wiped the core out of the model in v6.12.
            # Re-state permeability and conductivity here so only core
            # loss is ADDED.
            L4.append('oDefinitionManager.EditMaterial("FERRITE_%s", '
                      '["NAME:FERRITE_%s", "CoordinateSystemType:=", '
                      '"Cartesian", "BulkOrSurfaceType:=", 1,' % (g, g))
            L4.append('    ["NAME:PhysicsTypes", "set:=", '
                      '["Electromagnetic"]],')
            L4.append('    "permittivity:=", "1", "permeability:=", "%d", '
                      '"conductivity:=", "%.6g",' % (_mu_fea, _cond))
            L4.append('    ["NAME:core_loss_type", "property_type:=", '
                      '"ChoiceProperty", "Choice:=", "Power Ferrite"],')
            L4.append('    "core_loss_cm:=", "%.6g", "core_loss_x:=", '
                      '"%.6f", "core_loss_y:=", "%.6f", '
                      '"core_loss_kdc:=", "0", "mass_density:=", '
                      '"%gkg_per_m3", "core_loss_equiv_cut_depth:=", '
                      '"0.001meter"])' % (cm, xx, yy, dens))
            L4.append("# Power Ferrite loss uses this coefficient set across the sweep.")
            # v7.10.1: the set belongs to one frequency band of the material. Sweep points
            # outside that band are named, with what the set gives there against what the
            # material's own law for that frequency gives.
            band_hz = fit.get("band_Hz")
            if band_hz:
                bands = mat["core_loss"]["bands"]
                span = (min(b_["f_min_Hz"] for b_ in bands), max(b_["f_max_Hz"] for b_ in bands))
                count, outside, other, beyond = _eddy_sweep_bands(
                    sweep_start_hz, sweep_stop_hz, sweep_step_hz, band_hz, span)

                def khz(values):
                    return (", ".join("%.0f" % (f / 1e3) for f in values[:8])
                            + (", ..." if len(values) > 8 else "") + " kHz")
                if outside:
                    L4.append("# It is the material's %.0f-%.0f kHz band, so core loss from this sweep is VALID"
                              % (band_hz[0] / 1e3, band_hz[1] / 1e3))
                    L4.append("# INSIDE THAT BAND ONLY: %d of the %d sweep points lie outside it."
                              % (outside, count))
                if other:
                    far = max(other, key=lambda f: abs(np.log(f / f_hz)))
                    here = cm * far ** xx * 0.05 ** yy / 1e3
                    there = ferroxcube_Pv_kW_m3(mat["core_loss"], far, 50.0, temp_C)["Pv_kW_m3"]
                    L4.append("#   in another band of the material: %s." % khz(other))
                    L4.append("#   At %.0f kHz and 50 mT this set gives %.3f kW/m3; the material's own law"
                              % (far / 1e3, here))
                    L4.append("#   for that frequency gives %.3f." % there)
                if beyond:
                    L4.append("#   beyond the range the material is tabulated in (%.0f-%.0f kHz): %s."
                              % (span[0] / 1e3, span[1] / 1e3, khz(beyond)))
                if outside:
                    L4.append("# For core loss at one of those points, export again with the solve frequency there.")
        L4.append("")
        i_am = src.index('oDefinitionManager.AddMaterial(["NAME:FERRITE_')
        i_ae = src.index("\n", src.index('"conductivity:="', i_am)) + 1
        src = src[:i_ae] + "\n".join(L4) + src[i_ae:]

    # WINDING-BASED EXCITATION (from a recorded AEDT 2024.2 session):
    # a Winding group driven through coil terminals IS matrix-eligible
    # even with IsSolid=True, so ONE design yields both the R/L/k matrix
    # and true solid-conductor skin/proximity loss. (It is raw sheet
    # AssignCurrent with IsSolid=True that the matrix setup rejects.)
    L2 = []
    a = L2.append
    tv_name = maxwell_turns_vars(plan)
    a("# --- winding-based excitation: matrix-eligible AND solid ---")
    a('oModule = oDesign.GetModule("BoundarySetup")')
    for primary in primaries:
        a('oModule.AssignWindingGroup(["NAME:%s", "Type:=", "Current", '
          '"IsSolid:=", True, "Current:=", "%gA", "Resistance:=", "0ohm", '
          '"Inductance:=", "0nH", "Voltage:=", "0mV", '
          '"ParallelBranchesNum:=", "1", "Phase:=", "%ddeg"])'
          % (grp[primary.name], I_primary_A, phase_deg[primary.name]))
    a("# turns as local variables: the secondary currents stay")
    a("# parametric, so ampere-turn balance survives a turns edit")
    props = []
    for w_ in ws:
        props.append('["NAME:%s", "PropType:=", "VariableProp", '
                     '"UserDef:=", True, "Value:=", "%d"]'
                     % (tv_name[w_.name], w_.turns))
    if len(secs) > 1:
        props.append('["NAME:N_sectot", "PropType:=", "VariableProp", '
                     '"UserDef:=", True, "Value:=", "%s"]'
                     % "+".join(tv_name[w_.name] for w_ in secs))
    a('oDesign.ChangeProperty(["NAME:AllTabs", '
      '["NAME:LocalVariableTab", ["NAME:PropServers", '
      '"LocalVariables"], ["NAME:NewProps", %s]]])' % ", ".join(props))
    # BALANCED split: every secondary carries the same current PER
    # TURN, I_pri*N_pri/N_sectot, so sum(Ns_i*Is_i) = Np*Ip exactly.
    sect = "N_sectot" if len(secs) > 1 else (tv_name[secs[0].name] if secs else None)
    np_expr = "(" + "+".join(tv_name[p.name] for p in primaries) + ")"
    if len(secs) > 1:
        a("# BALANCED SPLIT: each secondary carries the SAME current,")
        a("# I_pri*N_pri/(sum of secondary turns), so the ampere-turn")
        a("# sum cancels the primary exactly. That is an equal-per-")
        a("# turn assumption, NOT the real load split - edit the")
        a("# per-winding Current (or use the voltage drive below) if")
        a("# your outputs are loaded unevenly.")
    for w_ in secs:
        a('oModule.AssignWindingGroup(["NAME:%s", "Type:=", "Current", '
          '"IsSolid:=", True, "Current:=", "%gA*%s/%s", '
          '"Resistance:=", "0ohm", "Inductance:=", "0nH", "Voltage:=", '
          '"0mV", "ParallelBranchesNum:=", "1", "Phase:=", "%ddeg"])'
          % (grp[w_.name], I_primary_A, np_expr, sect, phase_deg[w_.name]))
    if secs and not any(phase_deg.values()):
        a("# Opposite primary/secondary terminal orientations give cancellation")
        a("# for the equal-phase, ampere-turn balanced current-drive vector.")
    elif secs:
        # v7.10.1: an axis set by hand has put two opposing windings in one half
        a("# Terminal sheets in the same half of the ring stand for the same")
        a("# circulation, so the sources that must oppose are set 180 deg apart:")
        a("# " + ",  ".join("%s %s at %d deg" % (w_.name, "counter-clockwise" if sense[w_.name] > 0
                                                 else "clockwise", phase_deg[w_.name]) for w_ in ws) + ".")
        a("# Net ampere-turns of this drive: 0. Check one winding driven alone")
        a("# (a basis excitation) against the matrix signs before comparing loss.")
    for w_ in ws:
        a('oModule.DeleteBoundaries(["Cur_%s"])' % w_.name)
    for w_ in ws:
        a('oModule.AssignCoilTerminal(["NAME:%sT", "Objects:=", '
          '["ISECT_%s"], "Conductor number:=", "1", '
          '"Point out of terminal:=", False])' % (grp[w_.name], w_.name))
    for w_ in ws:
        a('oModule.AddWindingTerminals("%s", ["%sT"])'
          % (grp[w_.name], grp[w_.name]))
    if drive == "voltage":
        a("")
        a("# The primary voltage is the peak sinusoidal phasor amplitude.")
        if secs:
            a("# Each secondary closes through its own R_load. Maxwell solves the currents.")
        else:
            a("# Maxwell solves the current of this single voltage-driven winding.")
        vprops = ['["NAME:V_in", "PropType:=", "VariableProp", '
                  '"UserDef:=", True, "Value:=", "%gV"]' % V_in_V]
        for w_ in secs:
            sfx = "" if len(secs) == 1 else grp[w_.name][3:]
            vprops.append(
                '["NAME:I_load%s", "PropType:=", "VariableProp", '
                '"UserDef:=", True, "Value:=", "%gA"]'
                % (sfx, _load_of(I_load_A, w_.name)))
            vprops.append(
                '["NAME:R_load%s", "PropType:=", "VariableProp", '
                '"UserDef:=", True, "Value:=", '
                '"V_in*(%s/%s)/I_load%s"]'
                % (sfx, tv_name[w_.name], tv_name[wp.name], sfx))
        a('oDesign.ChangeProperty(["NAME:AllTabs", '
          '["NAME:LocalVariableTab", ["NAME:PropServers", '
          '"LocalVariables"], ["NAME:NewProps", %s]]])'
          % ", ".join(vprops))
        a('oModule.EditWindingGroup("%s", ["NAME:%s", "Type:=", '
          '"Voltage", "IsSolid:=", True, "Current:=", "0A", '
          '"Resistance:=", "0ohm", "Inductance:=", "0nH", '
          '"Voltage:=", "V_in", "ParallelBranchesNum:=", "1", '
          '"Phase:=", "0deg"])' % (grp[wp.name], grp[wp.name]))
        for w_ in secs:
            sfx = "" if len(secs) == 1 else grp[w_.name][3:]
            a('oModule.EditWindingGroup("%s", ["NAME:%s", "Type:=", '
              '"Voltage", "IsSolid:=", True, "Current:=", "0", '
              '"Resistance:=", "R_load%s", "Inductance:=", "0nH", '
              '"Voltage:=", "0mV", "ParallelBranchesNum:=", "1", '
              '"Phase:=", "0deg"])'
              % (grp[w_.name], grp[w_.name], sfx))
    a("")
    i_p = src.index('oParam = oDesign.GetModule('
                    '"MaxwellParameterSetup")')
    src = src[:i_p] + "\n".join(L2) + src[i_p:]
    i_am = src.index("oParam.AssignMatrix(")
    i_ae = src.index("\n", i_am)
    entries = ", ".join('["NAME:MatrixEntry", "Source:=", "%s"]'
                        % grp[w_.name] for w_ in ws)
    src = (src[:i_am]
           + 'oParam.AssignMatrix(["NAME:Matrix1", '
             '["NAME:MatrixEntry", %s]])' % entries
           + src[i_ae:])
    # setup: EddyCurrent at f_hz (replace the magnetostatic setup line)
    i0 = src.index('oAnalysis.InsertSetup("Magnetostatic"')
    i1 = src.index("\n", i0)
    setup = ('oAnalysis.InsertSetup("EddyCurrent", ["NAME:Setup1", '
             '"Enabled:=", True, "MaximumPasses:=", 15, '
             '"MinimumPasses:=", 5, "MinimumConvergedPasses:=", 2, '
             '"PercentRefinement:=", 30, "SolveFieldOnly:=", False, '
             '"PercentError:=", 0.5, "Frequency:=", "%gHz", '
             '"HasSweepSetup:=", False, "UseHighOrderShapeFunc:=", '
             'False])' % f_hz)
    tail = []
    w = tail.append
    objs_on = [wd.name for wd in ws]
    objs_off = ["PCB"] + (["CORE_BOT", "CORE_TOP"] if core is not None
                          else []) + ["Region"]
    w("# eddy effects + displacement current, explicit for every object")
    w("# (exactly as recorded: windings ON, dielectric/core/region OFF)")
    w('oModule = oDesign.GetModule("BoundarySetup")')
    w("try:")
    w('    oModule.SetEddyEffect(["NAME:Eddy Effect Setting",')
    w('        ["NAME:EddyEffectVector",')
    ee = ['         ["NAME:Data", "Object Name:=", "%s", '
          '"Eddy Effect:=", %s, "Displacement Current:=", %s]'
          % (nm, flag, flag)
          for nm, flag in ([(n, "True") for n in objs_on]
                           + [(n, "False") for n in objs_off])]
    w(",\n".join(ee) + "]])")
    w("except Exception:")
    w("    pass")
    if core is not None:
        _cl = core_loss_enabled
        w("# core loss %s: %s"
          % ("ENABLED" if _cl else "off",
             "Power Ferrite coefficients are defined above, so the "
             "CoreLoss report is meaningful" if _cl else
             "Steinmetz owns core loss analytically"))
        w("try:")
        # SetCoreLoss selects the bodies by name. Its second parameter
        # controls feedback on the field, independently of that selection.
        w('    oModule.SetCoreLoss(["CORE_BOT", "CORE_TOP"], True)' if _cl else
          '    oModule.SetCoreLoss([], False)')
        w("except Exception:")
        w("    pass")
    if sweep_start_hz == sweep_stop_hz == f_hz:
        sweep_settings = '"HasSweepSetup:=", False, '
    else:
        sweep_settings = (
            '"HasSweepSetup:=", True, ["NAME:SweepRanges", ["NAME:Subrange", '
            '"RangeType:=", "LinearStep", "RangeStart:=", "%gHz", '
            '"RangeEnd:=", "%gHz", "RangeStep:=", "%gHz"]], '
            % (sweep_start_hz, sweep_stop_hz, sweep_step_hz))
    w("# Eddy Current adaptive setup")
    w('oAnalysis.EditSetup("Setup1", ["NAME:Setup1", "Enabled:=", True, '
      '["NAME:MeshLink", "ImportMesh:=", False], "MaximumPasses:=", 15, '
      '"MinimumPasses:=", 5, "MinimumConvergedPasses:=", 2, '
      '"PercentRefinement:=", 30, "SolveFieldOnly:=", False, '
      '"PercentError:=", 0.5, "SolveMatrixAtLast:=", True, '
      '"UseNonLinearIterNum:=", False, "UseCacheFor:=", ["Pass"], '
      '"UseIterativeSolver:=", False, "RelativeResidual:=", 1E-05, '
      '"NonLinearResidual:=", 0.0001, "RelaxationFactor:=", 1, '
      '"SmoothBHCurve:=", False, "Frequency:=", "%gHz", '
      '%s'
      '"SaveAllFields:=", True, "UseHighOrderShapeFunc:=", False, '
      '"ImportMeshForMuLink:=", False, "LossAdaptiveCtrl:=", "0.5", '
      '"UseMuLink:=", False])'
      % (f_hz, sweep_settings))
    if mat is not None:
        field_mat = mat
        if freq_dep_material and _act_ok:
            field_mat = dict(mat, A_L_model="effective", mu_e=mu_e_at(mat, material_grade, f_hz))
        try:
            tail.extend(_eddy_field_reference(
                d, plan, stack, core, field_mat, mat, gap_mm, t_adh_um,
                pcb_bottom_clearance_mm, f_hz, temp_C, drive, I_primary_A, V_in_V,
                I_load_A, sense, grp))
        except (ValueError, ArithmeticError, ImportError, RuntimeError, np.linalg.LinAlgError) as exc:
            w("# Studio 2D copper reference unavailable: " + str(exc).replace("\n", " "))
    else:
        w("# Studio 2D copper reference unavailable without a specified core material.")
    w("try:")
    w('    oFields = oDesign.GetModule("FieldsReporter")')
    for wd in ws:
        w('    oFields.EnterQty("OhmicLoss")')
        w('    oFields.EnterVol("%s")' % wd.name)
        w('    oFields.CalcOp("Integrate")')
        w('    oFields.AddNamedExpression("P_cu_%s", "Fields")'
          % wd.name)
    w("except Exception:")
    w("    pass")
    if ws:
        w("")
        w("# data-table reports (recorded form): R/L/CplCoef matrices and")
        w("# per-winding loss vs frequency. After Analyze these populate")
        w("# directly - no Fields Calculator needed.")
        w('oReport = oDesign.GetModule("ReportSetup")')
        gl = [grp[w_.name] for w_ in ws]
        cells = lambda q: ["%s(%s,%s)" % (q, a_, b_)
                           for a_ in gl for b_ in gl]
        sweep_vars = "".join(
            '"%s:=", ["Nominal"], ' % v
            for v in sorted(set(maxwell_turns_vars(plan).values())))
        for title, quants in (
                ("Table 1", cells("R")),
                ("L Table 1", cells("L")),
                ("Coupling Coeff Table 1", cells("CplCoef")),
                ("Loss Table 1",
                 (["CoreLoss"] if core_loss_enabled else [])
                 + ["PerWindingSolidLoss(%s)" % g_ for g_ in gl]
                 + ["SolidLoss"])):
            w("try:")
            w('    oReport.CreateReport("%s", "EddyCurrent", '
              '"Data Table", "Setup1 : LastAdaptive", '
              '["Context:=", "Matrix1", "Domain:=", "Sweep"], '
              '["Freq:=", ["All"], %s], '
              '["X Component:=", "Freq", "Y Component:=", [%s]])'
              % (title, sweep_vars.rstrip(", "),
                 ", ".join('"%s"' % q for q in quants)))
            w("except Exception:")
            w("    pass")
    if len(ws) >= 2:
        w("")
        w("# field plots (recorded form): |J| on the WINDINGS only and")
        w("# |B| on the CORES only. Restricting the object list is what")
        w("# makes the colour scale usable - including PCB/Region drags")
        w("# the log scale across ~29 decades (their loss is ~0), every")
        w("# conductor saturates into the top band, and only the")
        w("# externally visible copper (vias, pins, jumpers) appears to")
        w("# glow while the buried coil layers are hidden from view.")
        w('oFields = oDesign.GetModule("FieldsReporter")')
        _iv = "Freq='%gkHz' Phase='0deg'" % (f_hz / 1e3)
        plots = [("Mag_J1", "Mag_J", "J", [wd.name for wd in ws])]
        if core is not None:
            plots.append(("Mag_B1", "Mag_B", "B",
                          ["CORE_BOT", "CORE_TOP"]))
        for pname, qty, folder, objs in plots:
            w("try:")
            w('    oFields.CreateFieldPlot(["NAME:%s", "SolutionName:=", '
              '"Setup1 : LastAdaptive", "UserSpecifyName:=", 0, '
              '"UserSpecifyFolder:=", 0, "QuantityName:=", "%s", '
              '"PlotFolder:=", "%s", "StreamlinePlot:=", False, '
              '"AdjacentSidePlot:=", False, "FullModelPlot:=", False, '
              '"IntrinsicVar:=", "%s", "PlotGeomInfo:=", [1, "Volume", '
              '"ObjList", %d, %s], "FilterBoxes:=", [0],'
              % (pname, qty, folder, _iv, len(objs),
                 ", ".join('"%s"' % o for o in objs)))
            w('        ["NAME:PlotOnVolumeSettings", "PlotIsoSurface:=", '
              'True, "PointSize:=", 1, "Refinement:=", 0, '
              '"CloudSpacing:=", 0.5, "CloudMinSpacing:=", -1, '
              '"CloudMaxSpacing:=", -1, "ShadingType:=", 0, '
              '"IsoMapTransparency:=", True, "IsoTransparency:=", 0.9, '
              '"IsoTransScaleThreshold:=", 0.2,')
            w('         ["NAME:Arrow3DSpacingSettings", '
              '"ArrowUniform:=", True, "ArrowSpacing:=", 0, '
              '"MinArrowSpacing:=", 0, "MaxArrowSpacing:=", 0]],')
            w('        "EnableGaussianSmoothing:=", False, '
              '"SurfaceOnly:=", False], "Field")')
            w("except Exception:")
            w("    pass")
    src = src[:i0] + setup + "\n" + "\n".join(tail) + src[i1:]
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    return path


def _comparison_winding_reports(script, plan, phase_deg, peak):
    """Use the same port-level result names in both physical PCB fixtures."""
    for old, new in (("Table 1", "Winding R"), ("L Table 1", "Winding L")):
        script = script.replace('oReport.CreateReport("%s"' % old,
                                'oReport.CreateReport("%s"' % new)
    expression = maxwell_balanced_power_expression(plan, phase_deg, peak)
    report = [
        'try:',
        '    oReport.CreateReport("Balanced copper loss", "EddyCurrent", "Data Table",',
        '        "Setup1 : LastAdaptive", ["Context:=", "Matrix1", "Domain:=", "Sweep"],',
        '        ["Freq:=", ["All"]], ["X Component:=", "Freq", "Y Component:=", [%r]])' % expression,
        'except Exception as error:',
        '    oDesktop.AddMessage(oProject.GetName(), oDesign.GetName(), 1,',
        '        "Balanced loss report unavailable. Use the Winding R table: " + str(error))',
    ]
    return script.replace("oProject.Save()", "\n".join(report) + "\noProject.Save()")


def export_maxwell_eddy_comparison(folder, d: Derived, plan: WindingPlan, stack: Stackup,
                                   *, prefix="planar", overwrite=False, core=None,
                                   pcb_margin=1.5, gap_mm=0.0, mat=None,
                                   material_grade=None, f_hz=500e3, temp_C=100.0,
                                   I_primary_A=1.0, t_adh_um=0.0,
                                   pcb_bottom_clearance_mm=None, freq_dep_material=True):
    """Write three independent AEDT 3D Eddy Current builds for one frequency and stack.

    All three use one fixed vacuum region, peak current convention and adaptive
    frequency. A matrix reduction connects the ideal closed foils. Existing
    output files require explicit overwrite. Return the three paths by fixture.
    """
    validate_export_names(plan)
    if material_grade is not None:
        _check_aedt_label(material_grade, "material")
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from planar_magnetics_eddy_boundary import boundary_script, comparison_region, fixed_region_script
    from planar_magnetics_eddy_rings import ring_script

    if not isinstance(prefix, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", prefix):
        raise ValueError("Use a filename prefix containing letters, numbers, periods, dashes or underscores.")
    output = Path(folder)
    output.mkdir(parents=True, exist_ok=True)
    names = {mode: output / ("%s_eddy_%s.py" % (prefix, mode))
             for mode in ("jumper", "boundary", "rings")}
    for path in names.values():
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError("Expected a regular output file at %s" % path)
        if path.exists() and not overwrite:
            raise FileExistsError(str(path))

    core = core or CoreDims()
    settings = dict(core=core, pcb_margin=pcb_margin, gap_mm=gap_mm,
                    mat=mat, material_grade=material_grade, f_hz=f_hz,
                    I_primary_A=I_primary_A, drive="current", temp_C=temp_C,
                    t_adh_um=t_adh_um, pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                    freq_dep_material=freq_dep_material)
    bounds = comparison_region(d, plan, stack, **settings)
    _, phase_deg = maxwell_drive_phases(d, plan, stack)
    with TemporaryDirectory(dir=output) as stage_dir:
        stage = Path(stage_dir)
        template = stage / "template.py"
        export_maxwell_eddy_script(template, d, plan, stack,
                                   sweep_start_hz=f_hz, sweep_stop_hz=f_hz,
                                   sweep_step_hz=f_hz, **settings)
        jumper = template.read_text(encoding="utf-8")
        for mode, render in (("jumper", None), ("boundary", boundary_script), ("rings", ring_script)):
            script = jumper if render is None else render(jumper, d, plan, stack, **settings)
            if mode != "rings":
                script = _comparison_winding_reports(script, plan, phase_deg, I_primary_A)
            script = fixed_region_script(script, bounds)
            script = script.replace("planar_xfmr_eddy", "%s_eddy_%s" % (prefix, mode))
            dest = names[mode]
            compile(script, dest.name, "exec")
            (stage / dest.name).write_text(script, encoding="utf-8")

        # Reserve all three names before installing any file. A failed export
        # restores earlier files and removes only destinations created here.
        lock = output / (".%s_eddy_export.lock" % prefix)
        try:
            lock.mkdir()
        except FileExistsError as exc:
            raise OSError("Another comparison export is installing files in %s" % output) from exc
        created, backups = [], {}
        try:
            for path in names.values():
                try:
                    path.open("xb").close()
                    created.append(path)
                except FileExistsError:
                    if not overwrite:
                        raise
                    if path.is_symlink() or not path.is_file():
                        raise ValueError("Expected a regular output file at %s" % path)
                    backup = stage / (path.name + ".previous")
                    path.replace(backup)
                    backups[path] = backup
            for path in names.values():
                (stage / path.name).replace(path)
        except BaseException:
            for path in created:
                path.unlink(missing_ok=True)
            for path, backup in backups.items():
                backup.replace(path)
            raise
        finally:
            lock.rmdir()
    return {mode: str(path) for mode, path in names.items()}



# Empirical 3D calibration: Maxwell 3D eddy sweep, 2026-07-28, hardware
# config (ER23/3.6/13 + 3F35, 9L full interleave 5T/4T, 2 oz, 0.2 mm
# polyimide, via_area 1.6). Winding-only 3D resistance after removing the
# modeled test leads; matrix-vs-field-integral self-consistency was 0.00%
# at all seven points. Excess over 1D Dowell fits ~f^0.33 (sub-sqrt(f):
# saturating slit/tab crowding + edge effects).
MAXWELL_EDDY_CAL_2026_07 = {
    "f_hz":      [150e3, 250e3, 350e3, 450e3, 550e3, 650e3, 750e3],
    "R3d_P1_mohm": [16.38, 17.08, 17.52, 17.85, 18.12, 18.35, 18.56],
    "R3d_S1_mohm": [12.48, 12.93, 13.22, 13.43, 13.61, 13.75, 13.88],
}


def acr_3d_factor_at(f_hz: float, d: Derived = None,
                     plan: WindingPlan = None,
                     stack: Stackup = None, core: CoreDims = None) -> float:
    """Loss-weighted 3D/1D copper factor from the Maxwell calibration
    sweep, interpolated in frequency (clamped to 150-750 kHz). With the
    geometry arguments supplied, the 1D reference is recomputed for that
    stack; without them, the calibration config's own 1D values are used.
    At 350 kHz this returns ~1.25 - the operating_point() suggestion.
    """
    cal = MAXWELL_EDDY_CAL_2026_07
    f = min(max(f_hz, cal["f_hz"][0]), cal["f_hz"][-1])
    r3p = np.interp(f, cal["f_hz"], cal["R3d_P1_mohm"])
    r3s = np.interp(f, cal["f_hz"], cal["R3d_S1_mohm"])
    # Per-winding RATIOS transfer between designs; ABSOLUTE resistances
    # do not (a 2T x 3p secondary is 1.8 mohm, not 13 mohm). Compute the
    # calibration config's own per-winding 3D/1D ratios, then weight
    # them by the TARGET design's 1D loss split. (v6 fix: the previous
    # absolute-transfer formula inflated the factor ~4x for designs
    # whose winding resistances differ from the calibration config.)
    # Pinned: the reference geometry must not follow the application
    # defaults (v7.6 moved the default slit from 0.6 to 0.3 mm).
    d_cal = derive(CoreDims(), Margins(via_area_dia=1.6,
                                       via_drill_mm=None, cu2cu=0.6))
    plan_cal = WindingPlan("transformer",
                           [Winding("P1", "primary", 5),
                            Winding("S1", "secondary", 4)])
    st_cal = Stackup(["P1", "S1"] * 4 + ["P1"], "2 oz", 0.2, er=3.4,
                     tan_d=0.0, diel_name="Polyimide")
    ac_cal = ac_resistance(d_cal, plan_cal, st_cal, f)
    ratio_p = r3p / (ac_cal["windings"]["P1"]["R_ac"] * 1e3)
    ratio_s = r3s / (ac_cal["windings"]["S1"]["R_ac"] * 1e3)
    if all(arg is None for arg in (d, plan, stack)):
        ac, plan = ac_cal, plan_cal
    elif any(arg is None for arg in (d, plan, stack)):
        raise ValueError("supply geometry, winding plan and stack together")
    else:
        if plan.kind != "transformer":
            raise ValueError("the 3-D calibration requires a transformer")
        ac = ac_resistance(d, plan, stack, f, core=core)
    # Transfer the two measured role factors using the complete target
    # transformer's default balanced loss split, irrespective of name/order.
    losses = {w.name: ac["windings"][w.name]["P_cu_W"] for w in plan.windings}
    return sum(losses[w.name] * (ratio_p if w.role == "primary" else ratio_s)
               for w in plan.windings) / sum(losses.values())


CORE_LIBRARY_ER_PLANAR = {
    # From the Ansys Electronic Transformer ACT core database (MIT,
    # beliaev-maksim/ansys-electronic-transformer-act). Index order
    # decoded against our ER23/3.6/13 entry, which matches exactly:
    #   (a_nom, dout_nom, din_nom, half_h_nom, plate_nom, bd_nom)
    # Only LOW-PROFILE (planar) ER shapes are kept - the tall
    # wound-type ER sizes in the source file are excluded because our
    # geometry engine builds planar ring windings.
    # A_e/l_e/V_e are NOT in the source file: A_e is computed as
    # pi/4*din^2 (0.13% against the ER23 datasheet), but l_e and V_e
    # are datasheet effective quantities and must be supplied to use a
    # library core for flux or core-loss work.
    "Ferroxcube|ER11/2.5/6": (11, 8.7, 4.25, 2.45, 1.5, 6),
    "Ferroxcube|ER18/3.2/10": (18, 15.6, 6.2, 3.15, 1.6, 9.7),
    "Ferroxcube|ER23/3.6/13": (23.2, 20.2, 8, 3.6, 1.6, 12.5),
    "Ferroxcube|ER9.5/2.5/5": (9.5, 7.5, 3.5, 2.45, 1.6, 5),
    "Phillips|ER11": (11, 8.7, 4.25, 2.45, 1.5, 6),
    "Phillips|ER14.5": (14.5, 11.8, 4.8, 2.95, 1.55, 6.8),
    "Phillips|ER9.5": (9.5, 7.5, 3.5, 2.45, 1.6, 5),
    "TDK|ER25/6/15": (25, 21.7, 9.4, 5.5, 3.1, 14.8),
}

MATERIAL_LIBRARY = {
    # Same MIT source. Steinmetz is Maxwell's 'Power Ferrite' form:
    #     Pv [W/m3] = cm * f[Hz]**x * B[T]**y
    # 'mu' is the MATERIAL relative permeability vs frequency
    # (mu at f=0 is mu_i), NOT the effective core value - see
    # mu_e_at() for the mating-gap correction.
    "3C15": {"cm": 0.535, "x": 1.615, "y": 2.766,
        "density_kg_m3": 4800, "conductivity_S_m": 1,
        "mu": [(0, 1800), (98459.7, 1805), (128193, 1810), (164335, 1815),
            (197984, 1836), (246043, 1880), (296422, 1923.2), (346199,
            2014.6), (391975, 2086), (450747, 2160), (502486, 2236.5),
            (596048, 2426), (696140, 2631.2), (752323, 2724.5), (800517,
            2821.1), (825760, 2921.1), (851799, 2989.7), (892405, 3024.6),
            (920545, 2989.7), (949572, 2887.4), (994839, 2788.5),
            (1.05857e+06, 2454.2), (1.21729e+06, 1923.2), (1.37824e+06,
            1422.1), (1.46653e+06, 1208.8), (1.53644e+06, 1003.8),
            (1.58489e+06, 904.2), (1.66045e+06, 805.1), (1.7128e+06, 692.3),
            (1.76681e+06, 602.3), (1.88e+06, 500.2), (2.00043e+06, 405.9),
            (2.1957e+06, 300.1), (2.60454e+06, 200), (2.94892e+06, 139.5),
            (3.55273e+06, 90.7), (4.41513e+06, 60.4), (5.6599e+06, 39.8),
            (7.96386e+06, 24.1), (8.74124e+06, 21.2)]},
    "3C30": {"cm": 0.867, "x": 1.533, "y": 2.7,
        "density_kg_m3": 4800, "conductivity_S_m": 0.5,
        "mu": [(0, 2100), (100000, 2130), (197984, 2180), (296422, 2205),
            (398107, 2205), (494746, 2179.6), (605372, 2154.4), (800517,
            2080.5), (994839, 1963), (1.144e+06, 1873.8), (1.27532e+06, 1768),
            (1.3998e+06, 1629.7), (2.00043e+06, 1011.7), (2.94892e+06, 503.5),
            (3.78032e+06, 301.8), (6.02248e+06, 115), (9.15794e+06, 50.3),
            (1.24919e+07, 31)]},
    "3C34": {"cm": 1.06, "x": 1.5, "y": 2.8,
        "density_kg_m3": 4800, "conductivity_S_m": 0.2,
        "mu": [(0, 2100), (98459.7, 2102), (145144, 2104), (201081, 2107),
            (301059, 2110), (398107, 2114), (487125, 2120), (596048, 2160),
            (685417, 2245), (800517, 2436.8), (892405, 2583.2), (979515,
            2770.5), (1.144e+06, 2869.2), (1.33611e+06, 2869.2), (1.46653e+06,
            2613.5), (1.56048e+06, 2193.9), (1.68642e+06, 1619.8),
            (1.82253e+06, 1224.1), (1.90941e+06, 893.3), (2.03173e+06, 691),
            (2.1957e+06, 504.3), (2.30037e+06, 404), (2.48603e+06, 301.8),
            (2.77138e+06, 200.6), (3.23677e+06, 138.1), (3.78032e+06, 99.6),
            (4.84611e+06, 59.6), (6.21239e+06, 39.6), (7.25561e+06, 30.6)]},
    "3C81": {"cm": 2.55, "x": 1.485, "y": 2.51,
        "density_kg_m3": 4800, "conductivity_S_m": 1,
        "mu": [(0, 2700), (100000, 2712), (126153, 2732), (159145, 2750.4),
            (200766, 2848), (295700, 3018.5), (396876, 3200), (500670,
            3236.7), (602933, 3236.7), (796793, 3089.5), (974517, 2848),
            (1.32837e+06, 2448.4), (1.62466e+06, 2032.7), (2.01805e+06, 1401),
            (2.43025e+06, 811.1), (2.75082e+06, 509.4), (3.21164e+06, 305.3),
            (3.69202e+06, 200.9), (4.95527e+06, 81.1), (5.78538e+06, 50.9),
            (6.96706e+06, 30.1), (7.88608e+06, 21.3)]},
    "3C90": {"cm": 0.823, "x": 1.54, "y": 2.69,
        "density_kg_m3": 4800, "conductivity_S_m": 0.2,
        "mu": [(0, 2300), (98459.7, 2331.4), (142908, 2358.7), (197984, 2386.3),
            (296422, 2471.2), (398107, 2529.5), (494746, 2559.1), (596048,
            2559.1), (696140, 2559.1), (788187, 2529.5), (906366, 2442.6),
            (979515, 2386.4), (1.09195e+06, 2277.7), (1.27532e+06, 2051),
            (1.63487e+06, 1480.2), (2.12858e+06, 1007.8), (2.85877e+06,
            603.6), (4.02248e+06, 303.6), (6.40828e+06, 101.56), (9.30121e+06,
            40), (1.12057e+07, 25.4)]},
    "3C91": {"cm": 1.9, "x": 1.5, "y": 2.875,
        "density_kg_m3": 4800, "conductivity_S_m": 0.2,
        "mu": [(0, 3000), (100000, 3012.4), (136310, 3047.7), (197681, 3083.4),
            (300316, 3119.6), (396876, 3230.5), (492975, 3384.6), (593667,
            3758.7), (651480, 3847.3), (714924, 3984.1), (784547, 3984.1),
            (874388, 3938), (944792, 3847.3), (1.05298e+06, 3629.6),
            (1.15553e+06, 3230.5), (1.30795e+06, 2744.4), (1.43533e+06,
            2251.3), (1.8107e+06, 1031.5), (2.24915e+06, 401.5), (2.66691e+06,
            201.9), (3.80818e+06, 66.7), (5.69646e+06, 21.3)]},
    "3C94": {"cm": 2.18, "x": 1.44, "y": 2.725,
        "density_kg_m3": 4800, "conductivity_S_m": 0.2,
        "mu": [(0, 2300), (100000, 2392), (134304, 2420), (197984, 2477),
            (301059, 2565), (398107, 2595), (494746, 2625.3), (596048,
            2625.3), (696140, 2595), (788187, 2535.3), (878659, 2477),
            (994839, 2420.1), (1.10903e+06, 2283.4), (1.21729e+06, 2154.4),
            (1.31553e+06, 1963), (1.48948e+06, 1687.6), (1.7396e+06, 1353),
            (2.00043e+06, 1097.5), (2.41003e+06, 801.7), (3.13783e+06, 503.5),
            (4.02248e+06, 305.4), (5.31916e+06, 157.4), (6.40828e+06, 101.1),
            (1.1381e+07, 25.6)]},
    "3C96": {"cm": 0.244, "x": 1.6, "y": 2.576,
        "density_kg_m3": 4800, "conductivity_S_m": 0.2,
        "mu": [(0, 2000), (96943.1, 2051), (154442, 2075), (238522, 2100),
            (351615, 2124), (464960, 2148.8), (526439, 2174), (586867,
            2251.3), (696140, 2386.4), (800517, 2529.5), (892405, 2712.6),
            (994839, 2842), (1.09195e+06, 2943), (1.21729e+06, 2943),
            (1.31553e+06, 2842), (1.37824e+06, 2712.6), (1.46653e+06, 2500.2),
            (1.53644e+06, 2251.3), (1.60969e+06, 2027.2), (1.68642e+06,
            1605.9), (1.79446e+06, 1242.9), (1.90941e+06, 918.1),
            (2.00043e+06, 710.5), (2.16188e+06, 512.8), (2.30037e+06, 396.8),
            (2.48603e+06, 303.6), (2.7287e+06, 234.9), (3.04191e+06, 173.5),
            (3.498e+06, 119.5), (4.41513e+06, 72.4), (5.48688e+06, 50.5),
            (7.36912e+06, 30.9)]},
    "3F3": {"cm": 0.195, "x": 1.561, "y": 2.15,
        "density_kg_m3": 4750, "conductivity_S_m": 0.5,
        "mu": [(0, 2000), (98459.7, 2027.2), (197984, 2051), (398107, 2100),
            (494746, 2124), (596048, 2174), (696140, 2251.3), (788187,
            2304.4), (892405, 2386.3), (994839, 2500.2), (1.12638e+06,
            2589.1), (1.25567e+06, 2619.4), (1.37824e+06, 2619.4),
            (1.53644e+06, 2559.1), (1.7128e+06, 2414.3), (1.82253e+06,
            2251.3), (1.96962e+06, 2075), (2.16188e+06, 1846.9), (2.37291e+06,
            1550.8), (2.60454e+06, 1242.9), (2.81474e+06, 1019.6),
            (3.28741e+06, 603.6), (3.78032e+06, 300), (4.21424e+06, 188.3),
            (4.6256e+06, 122.3), (4.84611e+06, 100.3), (5.15655e+06, 88.3),
            (5.40237e+06, 77.7), (5.6599e+06, 70), (6.1167e+06, 60.1),
            (6.71377e+06, 49.3), (7.96386e+06, 39.5), (9.01688e+06, 34.3),
            (1.02091e+07, 31.3), (1.1559e+07, 28.8)]},
    "3F35": {"cm": 0.718, "x": 1.577, "y": 2.744,
        "density_kg_m3": 4750, "conductivity_S_m": 0.1,
        "mu": [(0, 1400), (100000, 1417.1), (200766, 1433.5), (305004, 1466.8),
            (500670, 1501), (693118, 1535.8), (901897, 1553.6), (1.05298e+06,
            1589.7), (1.22938e+06, 1626.7), (1.41327e+06, 1683.8),
            (1.62466e+06, 1742.8), (1.78288e+06, 1763), (1.89682e+06, 1763),
            (2.11403e+06, 1742.8), (2.43025e+06, 1683.8), (2.70854e+06,
            1608.1), (3.0187e+06, 1466.8), (3.5244e+06, 1307.6), (3.9893e+06,
            1100.5), (5.11117e+06, 719.3), (6.65074e+06, 404.8), (8.65406e+06,
            200.8), (1.16151e+07, 100.7), (1.39875e+07, 60.7), (1.51137e+07,
            50.5), (1.68445e+07, 39.7), (1.9364e+07, 31.9)]},
    "3F36": {"cm": 6.83, "x": 1.43902, "y": 3.26718,
        "density_kg_m3": 4750, "conductivity_S_m": 0.08333,
        "mu": [(0, 1600), (100000, 1617.1), (200766, 1633.5), (305004, 1666.8),
            (500670, 1701), (693118, 1735.8), (901897, 1753.6), (1.05298e+06,
            1789.7), (1.22938e+06, 1826.7), (1.41327e+06, 1883.8),
            (1.62466e+06, 1942.8), (1.78288e+06, 1963), (1.89682e+06, 1963),
            (2.11403e+06, 1942.8), (2.43025e+06, 1883.8), (2.70854e+06,
            1808.1), (3.0187e+06, 1666.8), (3.5244e+06, 1507.6), (3.9893e+06,
            1300.5), (5.11117e+06, 919.3), (6.65074e+06, 604.8), (8.65406e+06,
            400.8), (1.16151e+07, 300.7), (1.39875e+07, 260.7), (1.51137e+07,
            250.5), (1.68445e+07, 239.7), (1.9364e+07, 231.9)]},
    "3F4": {"cm": 2.981, "x": 1.368, "y": 2.1,
        "density_kg_m3": 4700, "conductivity_S_m": 0.1,
        "mu": [(0, 900), (98456.2, 911.1), (195227, 921.8), (393183, 932.6),
            (496531, 943.5), (699189, 954.5), (882970, 977), (1.03161e+06,
            1000), (1.20526e+06, 1023.5), (1.34394e+06, 1072.2), (1.52206e+06,
            1110.3), (1.64519e+06, 1149.7), (1.89246e+06, 1176.8),
            (2.1769e+06, 1176.8), (2.58322e+06, 1149.7), (3.01807e+06,
            1110.3), (3.41809e+06, 1072.2), (3.81137e+06, 1035.5),
            (4.31653e+06, 965.7), (4.73888e+06, 890.2), (5.12223e+06, 792.4),
            (5.45113e+06, 705.4), (6.36875e+06, 509.4), (7.44083e+06, 301.8),
            (8.29696e+06, 200.9), (9.54398e+06, 132.2), (1.13254e+07, 74.7),
            (1.34394e+07, 39.9), (1.52206e+07, 27.1), (1.64519e+07, 20.3),
            (1.80616e+07, 16.4)]},
    "4F1": {"cm": 15.358, "x": 1.29, "y": 2.181,
        "density_kg_m3": 4600, "conductivity_S_m": 1e-06,
        "mu": [(0, 80), (984562, 81.1), (2.01397e+06, 82), (5.04316e+06, 83),
            (7.10152e+06, 84.9), (8.96815e+06, 86), (1.03161e+07, 87),
            (1.24335e+07, 89), (1.61979e+07, 92.1), (1.92213e+07, 94.3),
            (2.2457e+07, 97.7), (2.66487e+07, 101.1), (2.97148e+07, 106),
            (3.36533e+07, 111), (3.58141e+07, 115), (3.87113e+07, 119),
            (4.2499e+07, 123.2), (4.73888e+07, 124.7), (5.12223e+07, 124.7),
            (5.5366e+07, 121.8), (5.8921e+07, 115), (6.27043e+07, 108.4),
            (6.46861e+07, 100), (6.77768e+07, 90), (7.44083e+07, 70.5),
            (8.04277e+07, 50.3), (8.96815e+07, 32.7), (1.03161e+08, 20),
            (1.13254e+08, 14.5), (1.24335e+08, 10.2), (1.45265e+08, 7.1),
            (1.61979e+08, 5), (1.77828e+08, 4), (2.04555e+08, 3)]},
}

# ------------------------------------------------------------------------------
# 14. LTSPICE EXPORT (native schematic, symbol, test bench, netlist)
# ------------------------------------------------------------------------------
# v7.7.0. A folder with the lumped equivalent circuit as a drawn LTspice
# schematic. Every element value comes from a model the app already uses:
#   inductances  coupling()             shared magnetizing permeance A_L plus
#                                       one leakage inductance per winding
#   resistance   winding_dcr()          DC, link vias included
#   capacitance  winding_capacitance_network()   v7.8: the terminal network
#                                       that holds the interface energy; or
#                winding_capacitances() self and pair values, lumped (v7.7)
# By design: no core loss, no AC resistance, no dielectric loss.
#
# The schematic format is plain text. Only the symbols every LTspice install
# carries are used (res, cap, ind, ind2, voltage), in the three orientations
# whose pin positions were checked against schematics LTspice itself wrote
# (R0, M0, R90). Every wire ends on a pin or a junction, so connectivity does
# not depend on how a reader treats a wire that only passes over a pin.

LTSPICE_PINS = {                    # pin A, pin B in the symbol's own frame
    "res": ((16, 16), (16, 96)),
    "ind": ((16, 16), (16, 96)),
    "ind2": ((16, 16), (16, 96)),   # pin A carries the phase dot
    "cap": ((16, 0), (16, 64)),
    "voltage": ((0, 16), (0, 96)),  # + then -
}
_LT_SUFFIX = ((1e9, "G"), (1e6, "Meg"), (1e3, "k"), (1.0, ""), (1e-3, "m"),
              (1e-6, "u"), (1e-9, "n"), (1e-12, "p"), (1e-15, "f"))


def ltspice_point(x: int, y: int, orient: str, px: int, py: int) -> tuple:
    """Sheet position of a symbol-frame point for a symbol placed at (x, y)."""
    if orient == "R0":
        return x + px, y + py
    if orient == "M0":
        return x - px, y + py
    if orient == "R90":
        return x - py, y + px
    raise ValueError(f"unsupported LTspice orientation '{orient}'")


def ltspice_number(value: float, digits: int = 6) -> str:
    """A value with the SPICE scale suffix LTspice reads, ASCII only
    (u for micro, Meg for mega - a bare M would mean milli)."""
    value = float(value)
    if not np.isfinite(value):
        raise ValueError("LTspice export: non-finite element value")
    if value == 0:
        return "0"
    mag = abs(value)
    for scale, suffix in _LT_SUFFIX:
        if mag >= scale * (1 - 1e-12):
            break
    text = "%.*g" % (digits, value / scale)
    if "e" in text or "E" in text:          # outside the suffix table
        return "%.*g" % (digits, value)
    return text + suffix


def _ltspice_quantity(value: float, unit: str) -> str:
    """'12.595 mohm', '177.866 uH': a value with its prefix and unit, for notes."""
    text = ltspice_number(value)
    digits = text.rstrip("GMegkmunpf")
    return "%s %s%s" % (digits, text[len(digits):], unit)


def _ltspice_frequency(f_hz: float) -> str:
    """'1.174 MHz': a frequency for notes, four digits."""
    for scale, unit in ((1e9, "GHz"), (1e6, "MHz"), (1e3, "kHz")):
        if f_hz >= scale:
            return "%.4g %s" % (f_hz / scale, unit)
    return "%.4g Hz" % f_hz


def ltspice_name(text: str, fallback: str = "planar_magnetic") -> str:
    """A file, symbol and subcircuit name LTspice accepts everywhere."""
    out = "".join(ch if (ch.isascii() and ch.isalnum()) or ch == "_" else "_"
                  for ch in str(text).strip())
    out = "_".join(part for part in out.split("_") if part)
    return out or fallback


def ltspice_model(d: Derived, plan: WindingPlan, stack: Stackup,
                  core: CoreDims = None, mat: dict = None,
                  gap_mm: float = 0.0, t_adh_um: float = 0.0,
                  temp_C: float = 25.0, leakage: str = "inductors",
                  A_L_nH: float = None, capacitance: str = "network",
                  strays: bool = True, pcb_bottom_clearance_mm: float = None, *,
                  field_solver=None, field_f_hz=None, field_mesh="standard") -> dict:
    """Element values of the lumped equivalent circuit.

    Default L uses the static window-energy model. Pass field_solver and
    field_f_hz to freeze a device-plane field L matrix at one frequency.
    It supplies all self and mutual L. R stays DC, taken from that solver.
    The returned field["shorts"] uses AC R for diagnostics only.

    v7.9.1: four or more windings always use the coupling form (their
    leakage is a full matrix, see coupling()). strays=True (default) puts
    the capacitances of stray_capacitances() into the circuit as well:
    copper layers with one layer between them and the path through the
    floating core, so two windings that do not face each other can still
    carry capacitors. strays=False is the adjacent-plate circuit of v7.8.
    f_res_Hz and f_res_grounded_Hz are the first natural frequency of the
    lossless circuit.

    leakage = "inductors": each winding is  IN - R_dc - L_leak - L_winding - OUT
        with L_winding = N^2 * A_L and all winding inductors coupled at K = 1.
        That is exactly how coupling() builds its matrix (L_ii = N_i^2*A_L +
        l_i, L_ij = N_i*N_j*A_L), so any number of windings is reproduced.
    leakage = "coupling": each winding is  IN - R_dc - L_ii - OUT  and every
        pair carries its own K from the same matrix.
    The leakage star can have a negative leg (a winding sandwiched between
    two others). The export then uses the coupling form, which holds the
    same matrix with positive elements only, and says so.

    capacitance = "network" (v7.8, default): the terminal network of
        winding_capacitance_network() - one capacitor across each winding
        and four between every two windings that it couples (IN-IN,
        IN-OUT, OUT-IN, OUT-OUT). It holds the field energy for any set of
        winding voltages, so the charge passing between windings is right
        for whichever ends are held quiet. Single values can be negative.
    capacitance = "lumped" (the v7.7 circuit): C_self across each winding
        and each pair capacitance between the two IN terminals. It returns
        the reported self, pair and barrier values, but not how the charge
        between windings depends on both winding voltages.
    Either way the reported self, pair and barrier capacitances are what
    the circuit shows when measured as winding_capacitances() defines them.

    "bench" holds what the exported test bench should show at the first
    winding. Others open: R_open_ohm, L_open_H. Others shorted: R_short_ohm
    (the plateau), L_short_H (the high-frequency end) and, for three or
    more windings, L_short_low_H (just above the plateau, where the shorted
    windings still share the current by resistance). First resonance with
    the others open: C_open_F and f_res_Hz with them floating, as the bench
    is drawn; C_grounded_F and f_res_grounded_Hz with every OUT terminal
    grounded. Q_grounded_C: the charge pushed into another winding per
    volt across the first, every OUT terminal grounded and the others open
    (signed; positive when that winding ends up holding positive charge),
    for each winding where the bench can show it, inside Q_band_Hz.
    """
    validate_export_names(plan)
    if leakage not in ("inductors", "coupling"):
        raise ValueError("LTspice export: leakage must be 'inductors' or 'coupling'")
    if capacitance not in ("network", "lumped"):
        raise ValueError("LTspice export: capacitance must be 'network' or 'lumped'")
    if core is None:
        core = CoreDims()
    stack.validate(plan)
    _rho_cu(temp_C)
    if field_solver is None:
        if field_f_hz is not None:
            raise ValueError("A field frequency requires a field solver.")
        if A_L_nH is None:
            if mat is None:
                raise ValueError("LTspice export needs a material model or an A_L value")
            A_L_nH = resolve_A_L_nH(mat, core, gap_mm, t_adh_um)
        cp = coupling(d, plan, stack, A_L_nH=A_L_nH, gap_mm=0.0, core=core)
        dc = winding_dcr(d, plan, stack, temp_C)
        resistance = {n: w["R_total"] for n, w in dc["windings"].items()}
        field = None
    else:
        from planar_magnetics_inductance import field_inductance
        if A_L_nH is not None:
            raise ValueError("Field inductance already includes core flux. Omit the A_L override.")
        field = cp = field_inductance(
            d, plan, stack, core, mat, f_hz=field_f_hz, temp_C=temp_C,
            solver=field_solver, mesh=field_mesh, gap_mm=gap_mm, t_adh_um=t_adh_um,
            pcb_bottom_clearance_mm=pcb_bottom_clearance_mm)
        resistance = field["R_dc_ohm"]
    around = dict(core=core if strays else None,
                  pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                  t_adh_um=t_adh_um)
    caps = winding_capacitances(d, plan, stack, **around)
    names = list(cp["names"])
    L = np.array(cp["L_H"], dtype=float)
    K = np.array(cp["k_matrix"], dtype=float)
    # v7.9.1: four or more windings carry a full leakage matrix, which no set
    # of one-per-winding leakage inductors can hold, so the K factors carry it.
    no_star = cp["leakage_form"] in ("matrix", "field")
    if field:
        # Positive diagonal scaling preserves definiteness. Check the K
        # coefficients at the actual precision of the exported statements.
        drawn_k = np.array([[float("%.12g" % k) for k in row] for row in K])
        if np.linalg.eigvalsh(drawn_k)[0] <= 0:
            raise ValueError("Field coupling is too close to singular at LTspice export precision.")
    star = {} if no_star else {n: float(cp["star"]["l_H"][n]) for n in names}
    lam = A_L_nH * 1e-9 if not field else None

    form, negative = leakage, [n for n in names if star.get(n, 0.0) < 0]
    if len(names) < 2:
        form = "inductors"                   # one winding: nothing to couple
    elif form == "inductors" and (negative or no_star):
        form = "coupling"
    order = {n: i for i, n in enumerate(names)}
    reported = {}                            # pair capacitance as reported, winding order
    for (a, b), c in caps["C_pairs_pF"].items():
        if c > 0:
            reported[tuple(sorted((a, b), key=order.get))] = float(c) * 1e-12
    if capacitance == "network":
        branch = (caps.get("network")
                  or winding_capacitance_network(d, plan, stack, **around))["branches_pF"]
        floor = 1e-9 * max((abs(v) for v in branch.values()), default=0.0)
        value = lambda p, q: (branch[(p, q)] * 1e-12 if abs(branch[(p, q)]) > floor else 0.0)
        across = {n: value(n + "_IN", n + "_OUT") for n in names}
        pairs = [{"a": a, "b": b, "ends": (ea, eb), "C_F": value(a + "_" + ea, b + "_" + eb),
                  "name": "C_%s%s_%s%s" % (a, ea[0].lower(), b, eb[0].lower())}
                 for i, a in enumerate(names) for b in names[i + 1:]
                 for ea in ("IN", "OUT") for eb in ("IN", "OUT")]
        pairs = [p for p in pairs if p["C_F"] != 0.0]
    else:
        across = {n: float(caps["self"][n]["C_self_pF"]) * 1e-12 for n in names}
        pairs = [{"a": a, "b": b, "ends": ("IN", "IN"), "C_F": c, "name": "C_%s_%s" % (a, b)}
                 for (a, b), c in sorted(reported.items(),
                                         key=lambda kv: (order[kv[0][0]], order[kv[0][1]]))]
    windings = []
    for i, w in enumerate(plan.windings):
        explicit = form == "inductors" and not field
        windings.append({
            "name": w.name, "role": w.role, "turns": int(w.turns),
            "parallel": int(w.parallel),
            "R_dc_ohm": float(resistance[w.name]),
            "L_winding_H": float(w.turns ** 2 * lam) if explicit else float(L[i, i]),
            "L_leak_H": (star[w.name] if explicit and star.get(w.name, 0.0) > 0 else None),
            "L_self_H": float(L[i, i]),
            "C_self_F": float(caps["self"][w.name]["C_self_pF"]) * 1e-12,
            "C_across_F": float(across[w.name]),
        })
    if len(names) < 2:
        couplings = []
    elif form == "inductors":
        couplings = [{"name": "K1", "inductors": ["L_" + n for n in names], "k": 1.0}]
    else:
        couplings = [{"name": "K%d" % (m + 1),
                      "inductors": ["L_" + names[i], "L_" + names[j]],
                      "k": float(K[i, j])}
                     for m, (i, j) in enumerate((i, j) for i in range(len(names))
                                                for j in range(i + 1, len(names)))]
    # nodal matrix of the capacitors as drawn, terminals in netlist order
    terminals = [n + end for n in names for end in ("_IN", "_OUT")]
    at = {t: k for k, t in enumerate(terminals)}
    C = np.zeros((len(terminals), len(terminals)))
    drawn = [(n + "_IN", n + "_OUT", across[n]) for n in names] + \
            [(p["a"] + "_" + p["ends"][0], p["b"] + "_" + p["ends"][1], p["C_F"]) for p in pairs]
    for p, q, c in drawn:
        C[at[p], at[p]] += c
        C[at[q], at[q]] += c
        C[at[p], at[q]] -= c
        C[at[q], at[p]] -= c
    # What the test bench should show at the first winding. Others open: its
    # own DC resistance, then its self inductance. Others shorted: a plateau
    # where the magnetizing reactance is already large and the leakage
    # reactance still small, so the shorted windings share the current by
    # their resistances (reflected resistances in parallel); above it the
    # short-circuit inductance, where the inductance matrix sets the sharing.
    # With two or more shorted windings the inductance is not one value: while
    # they still share by resistance it is the first leakage leg plus the
    # reflected legs of the others weighted by the squares of their shares
    # (L_short_low_H); it falls to L_short_H as the leakage legs take over.
    # First resonance with the others open. Each winding carries the voltage
    # the inductance ratios give it; the capacitance seen at the first winding
    # is then x' C x. On the bench the other windings float (their OUT
    # terminals reach ground through RGND), so each settles at the level that
    # leaves it without net charge - the minimum of x' C x over those levels.
    # With every OUT terminal grounded the levels are zero.
    R = np.array([wd["R_dc_ohm"] for wd in windings])
    turns = np.array([wd["turns"] for wd in windings], dtype=float)
    bench = {"driven": names[0], "R_open_ohm": float(R[0]), "L_open_H": float(L[0, 0])}
    if len(names) > 1:
        bench["R_short_ohm"] = float(R[0] + 1.0 / np.sum((turns[1:] / turns[0]) ** 2 / R[1:]))
        bench["L_short_H"] = float(L[0, 0] - L[1:, 0] @ np.linalg.solve(L[1:, 1:], L[1:, 0]))
    if len(names) > 2:
        reflect = (turns[0] / turns[1:]) ** 2
        share = 1.0 / (reflect * R[1:])
        share /= share.sum()
        if field:
            # Project the complete matrix on the resistance-sharing mode.
            flow = np.concatenate(([1.0], -share * turns[0] / turns[1:]))
            bench["L_short_low_H"] = float(flow @ L @ flow)
        elif no_star:
            # the same currents on the leakage matrix: 1 A in, shared by resistance
            flow = np.concatenate(([1.0], -share * turns[0] / turns[1:]))
            bench["L_short_low_H"] = float(flow @ np.array(cp["leakage_H"], dtype=float) @ flow)
        else:
            legs = np.array([star[n] for n in names], dtype=float)
            bench["L_short_low_H"] = float(legs[0] + np.sum(share ** 2 * reflect * legs[1:]))
    x = np.zeros(len(terminals))
    x[0::2] = L[:, 0] / L[0, 0]
    grounded = floating = float(x @ C @ x)
    if len(names) > 1:
        level = np.zeros((len(terminals), len(names) - 1))
        for k in range(1, len(names)):
            level[2 * k, k - 1] = level[2 * k + 1, k - 1] = 1.0
        pull = level.T @ C @ x
        floating -= float(pull @ np.linalg.lstsq(level.T @ C @ level, pull, rcond=None)[0])
    # v7.9.1: the resonance is the first natural frequency of the lossless
    # circuit, the inductance matrix against the capacitance the winding
    # voltages see. 1/(2 pi sqrt(L C)) with the capacitance above assumes the
    # windings keep their low-frequency voltage ratios all the way up; that
    # reads high, by little when the windings are tightly coupled and by
    # several percent when they are not. The capacitances stay what the first
    # winding shows below the resonance.
    resonance = lambda c: float(1.0 / (2 * np.pi * np.sqrt(L[0, 0] * c)))

    def first_mode(seen, estimate):
        try:
            half = np.linalg.cholesky(L)
            top = float(np.linalg.eigvalsh(half.T @ seen @ half).max())
        except np.linalg.LinAlgError:
            return estimate
        return float(1.0 / (2 * np.pi * np.sqrt(top))) if top > 0 else estimate

    ins = np.arange(0, len(terminals), 2)        # winding voltages sit on the IN terminals
    seen_grounded = C[np.ix_(ins, ins)]
    seen_floating = seen_grounded
    if len(names) > 1:
        tie = C[ins] @ level
        seen_floating = seen_grounded - tie @ np.linalg.lstsq(level.T @ C @ level, tie.T,
                                                              rcond=None)[0]
    least = 1e-9 * float(np.abs(C).max())       # below this the capacitance is rounding, not a value
    if floating > least:
        bench["C_open_F"] = floating
        bench["f_res_Hz"] = first_mode(seen_floating, resonance(floating))
    if len(names) > 1 and grounded > least:
        bench["C_grounded_F"] = grounded
        bench["f_res_grounded_Hz"] = first_mode(seen_grounded, resonance(grounded))
        # Charge the first winding pushes into each other winding, per volt
        # across it, with every OUT terminal grounded: the sum over that
        # winding's two terminals. It leaves through Rgnd_<w>, so the bench
        # reads it as I(Rgnd_<w>)/(2 pi f) - from 20 times the corner where
        # R_dc of the first winding stops holding the induced voltages back.
        # The source holds the first winding's voltage, so the reading carries
        # on through the resonance; the band given stops at a twentieth of it,
        # well clear of what the leakage inductances and the capacitors do
        # further up. Listed only where the bench can show it to about 1 % at
        # the low edge: a real share of what the first winding sees, and not a
        # small remainder (the part that follows the induced voltages,
        # q - q_still, at most twice q itself).
        hold = np.zeros(len(terminals))
        hold[0] = 1.0                           # the other windings carrying no voltage
        charge, still = C @ x, C @ hold
        pushed = {}
        for k, n in enumerate(names[1:], start=1):
            q, q_still = charge[2 * k] + charge[2 * k + 1], still[2 * k] + still[2 * k + 1]
            if abs(q) > 0.01 * grounded and abs(q - q_still) <= 2.0 * abs(q):
                pushed[n] = float(q)
        band = (20.0 * float(R[0]) / (2 * np.pi * float(L[0, 0])), bench["f_res_grounded_Hz"] / 20.0)
        if band[1] > band[0] and pushed:
            bench["Q_grounded_C"], bench["Q_band_Hz"] = pushed, band
    return {"form": form, "requested_form": leakage, "bench": bench,
            "capacitance": capacitance, "strays": caps["strays"],
            "negative_star": negative, "leakage_form": cp["leakage_form"],
            "leakage_fallback": bool(cp.get("leakage_fallback")),
            "names": names, "kind": plan.kind,
            "A_L_nH": None if field else float(A_L_nH), "temp_C": float(temp_C),
            "field": field,
            "gap_mm": float(gap_mm), "t_adh_um": float(t_adh_um),
            "windings": windings, "pairs": pairs, "couplings": couplings,
            "L_H": L.tolist(), "k_matrix": K.tolist(), "star_H": star,
            "leakage_pairs_H": {tuple(k): float(v)
                                for k, v in cp["leakage_pairs_H"].items()},
            "terminals": terminals, "C_matrix_F": C.tolist(),
            "C_pair_F": reported,
            "C_iso_F": float(caps["C_iso_pF"]) * 1e-12}


class _LtSheet:
    """Lines of one LTspice schematic, placed by pin position."""

    def __init__(self):
        self.wires, self.flags, self.symbols = [], [], []
        self.texts, self.lines = [], []

    def wire(self, *points):
        """Straight wires through the given points; each point ends a wire."""
        for (x1, y1), (x2, y2) in zip(points[:-1], points[1:]):
            if (x1, y1) != (x2, y2):
                if x1 != x2 and y1 != y2:
                    raise ValueError("LTspice export: diagonal wire")
                self.wires.append((x1, y1, x2, y2))

    def flag(self, x, y, name, port=False):
        self.flags.append((x, y, name, port))

    def line(self, x1, y1, x2, y2):
        self.lines.append((x1, y1, x2, y2))

    def text(self, x, y, string, size=2, directive=False):
        self.texts.append((x, y, size, ("!" if directive else ";") + string))

    def part(self, kind, orient, pin_a, name, value, extra=(), windows=()):
        """Place a two-pin symbol so that its pin A lands on pin_a.
        Returns the position of pin B."""
        (ax, ay), (bx, by) = LTSPICE_PINS[kind]
        ox, oy = ltspice_point(0, 0, orient, ax, ay)
        x, y = pin_a[0] - ox, pin_a[1] - oy
        self.symbols.append((kind, x, y, orient, name, value, tuple(extra), tuple(windows)))
        return ltspice_point(x, y, orient, bx, by)

    def block(self, name, x, y, inst):
        self.symbols.append((name, x, y, "R0", inst, None, (), ()))

    def extent(self):
        xs = [v for w in self.wires for v in (w[0], w[2])] + [f[0] for f in self.flags] \
            + [t[0] for t in self.texts] + [s[1] for s in self.symbols]
        ys = [v for w in self.wires for v in (w[1], w[3])] + [f[1] for f in self.flags] \
            + [t[1] for t in self.texts] + [s[2] for s in self.symbols]
        return min(xs), min(ys), max(xs), max(ys)

    def render(self) -> str:
        _, _, x1, y1 = self.extent()
        grid = lambda v: int(-(-(v + 240) // 16) * 16)
        out = ["Version 4", "SHEET 1 %d %d" % (max(880, grid(x1)), max(680, grid(y1)))]
        out += ["WIRE %d %d %d %d" % w for w in self.wires]
        for x, y, name, port in self.flags:
            out.append("FLAG %d %d %s" % (x, y, name))
            if port:
                out.append("IOPIN %d %d BiDir" % (x, y))
        for kind, x, y, orient, name, value, extra, windows in self.symbols:
            out.append("SYMBOL %s %d %d %s" % (kind, x, y, orient))
            out += ["WINDOW %s" % w for w in windows]
            out.append("SYMATTR InstName %s" % name)
            if value is not None:
                out.append("SYMATTR Value %s" % value)
            out += ["SYMATTR %s" % e for e in extra]
        out += ["TEXT %d %d Left %d %s" % t for t in self.texts]
        out += ["LINE Normal %d %d %d %d" % ln for ln in self.lines]   # drawing last, as LTspice saves it
        return "\r\n".join(out) + "\r\n"


# Sheet layout, in LTspice units (16 = one grid step). Primaries sit in the
# left column and secondaries in the right, each winding on its own row, and
# the right column is the mirror image of the left. The upright parts keep
# the label positions LTspice gives them, so the spacing leaves room for a
# ten-character value beside each one.
_LT = dict(x0=160, rail=96, row=272, tap=48, cself=128, r=288, leak=480,
           wind=672, gap=352, bridge=112, pair=320)
# Labels of a part turned R90: name centred above, value centred below, each
# 20 units off the axis (LTspice itself writes them 16 off, touching the body).
_LT_H_RES = ("0 -4 56 VBottom 2", "3 36 56 VTop 2")
_LT_H_IND = ("0 -4 56 VBottom 2", "3 36 56 VTop 2")
_LT_H_CAP = ("0 -4 32 VBottom 2", "3 36 32 VTop 2")


def _ltspice_rows(model: dict) -> tuple:
    """(left column, right column): primaries left, secondaries right. A part
    with no secondary keeps a single left column."""
    left = [w for w in model["windings"] if w["role"] == "primary"]
    right = [w for w in model["windings"] if w["role"] != "primary"]
    if not left:
        left, right = right[:1], right[1:]
    return left, right


def _ltspice_coupling_text(k: dict) -> str:
    return "%s %s %s" % (k["name"], " ".join(k["inductors"]),
                         "1" if k["k"] == 1.0 else "%.12g" % k["k"])


def _ltspice_model_sheet(model: dict, title: str, subtitle: str, notes: list) -> _LtSheet:
    g = _LT
    sheet = _LtSheet()
    left, right = _ltspice_rows(model)
    rows = max(len(left), len(right))
    coupled = len(model["windings"]) > 1
    # without leakage inductors the winding moves in to where they would sit
    x_wind = g["wind"] if any(w["L_leak_H"] for w in model["windings"]) else g["leak"]
    x_far = g["x0"] + 2 * x_wind + g["gap"]         # mirror: x -> x_far - x
    x_core = g["x0"] + x_wind + g["gap"] // 2
    x_text = g["x0"] - 96
    # The capacitors between windings form a labelled group below the
    # windings: one row for each pair of windings in the network form, four
    # to a row in the lumped form. Only the lumped form of a single row with
    # a winding on each side draws its one pair capacitor as a bridge over
    # the core.
    lumped = model["capacitance"] == "lumped"
    bridged = lumped and rows == 1 and bool(right) and len(model["pairs"]) == 1
    y0 = 304 if bridged else 192

    def cell(w, row, mirrored):
        m = (lambda x: x_far - x) if mirrored else (lambda x: g["x0"] + x)
        turn = "M0" if mirrored else "R0"
        hi = lambda x: max(m(x), m(x + 80))         # pin A end of a part turned R90
        yt = y0 + row * g["row"]
        yb = yt + g["rail"]
        n = w["name"]
        # IN rail from the terminal to the resistor; every stop ends a wire
        stops = [0] + ([g["tap"]] if bridged else []) + [g["cself"], g["r"]]
        sheet.wire(*[(m(x), yt) for x in stops])
        sheet.flag(m(0), yt, n + "_IN", port=True)
        sheet.flag(m(0), yb, n + "_OUT", port=True)
        # series resistance, then the leakage inductor (when there is one)
        sheet.part("res", "R90", (hi(g["r"]), yt), "R_" + n,
                   ltspice_number(w["R_dc_ohm"]), windows=_LT_H_RES)
        if w["L_leak_H"]:
            sheet.wire((m(g["r"] + 80), yt), (m(g["leak"]), yt))
            sheet.part("ind", "R90", (hi(g["leak"]), yt), "Llk_" + n,
                       ltspice_number(w["L_leak_H"]), extra=("SpiceLine Rser=0",),
                       windows=_LT_H_IND)
            sheet.wire((m(g["leak"] + 80), yt), (m(x_wind), yt))
        else:
            sheet.wire((m(g["r"] + 80), yt), (m(x_wind), yt))
        # Keep field self-L and K at matching precision in both outputs.
        winding_l = ltspice_number(w["L_winding_H"], 12 if model.get("field") else 6)
        # the winding itself, phase dot (pin A) on the IN rail
        if coupled:
            low = sheet.part("ind2", turn, (m(x_wind), yt), "L_" + n,
                             winding_l, extra=("Type ind",))
        else:
            low = sheet.part("ind", turn, (m(x_wind), yt), "L_" + n,
                             winding_l, extra=("SpiceLine Rser=0",))
        # OUT rail, and the capacitor across the winding hung between the rails
        sheet.wire(low, (m(x_wind), yb), (m(g["cself"]), yb), (m(0), yb))
        if w["C_across_F"]:
            top = (m(g["cself"]), yt + 16)
            sheet.wire((m(g["cself"]), yt), top)
            low = sheet.part("cap", turn, top, "C_" + n, ltspice_number(w["C_across_F"]))
            sheet.wire(low, (m(g["cself"]), yb))

    for row, w in enumerate(left):
        cell(w, row, False)
    for row, w in enumerate(right):
        cell(w, row, True)
    y_end = y0 + (rows - 1) * g["row"] + g["rail"]
    for dx in (-8, 8):                               # the core
        sheet.line(x_core + dx, y0 - 16, x_core + dx, y_end + 16)

    y = y_end + 96
    if bridged:
        p = model["pairs"][0]
        yy = y0 - g["bridge"]
        xl, xr = g["x0"] + g["tap"], x_far - g["tap"]
        sheet.wire((xl, y0), (xl, yy), (x_core - 32, yy))
        sheet.part("cap", "R90", (x_core + 32, yy), p["name"],
                   ltspice_number(p["C_F"]), windows=_LT_H_CAP)
        sheet.wire((x_core + 32, yy), (xr, yy), (xr, y0))
    elif model["pairs"]:
        if lumped:
            sheet.text(x_text, y, "Pair capacitances, lumped between the IN terminals", 2)
            stub, pitch = 64, g["pair"]
            spot = [(i % 4, i // 4) for i in range(len(model["pairs"]))]
        else:
            sheet.text(x_text, y, "Capacitances between the windings, one row for each pair", 2)
            stub, pitch = 80, g["pair"] + 32             # room for the longer names
            column = {("IN", "IN"): 0, ("IN", "OUT"): 1, ("OUT", "IN"): 2, ("OUT", "OUT"): 3}
            seen = []
            for p in model["pairs"]:
                if (p["a"], p["b"]) not in seen:
                    seen.append((p["a"], p["b"]))
            spot = [(column[p["ends"]], seen.index((p["a"], p["b"]))) for p in model["pairs"]]
        for (k, row), p in zip(spot, model["pairs"]):
            cx = g["x0"] + k * pitch
            cy = y + 80 + row * 112
            sheet.flag(cx, cy, p["a"] + "_" + p["ends"][0])
            sheet.wire((cx, cy), (cx + stub, cy))
            sheet.part("cap", "R90", (cx + stub + 64, cy), p["name"],
                       ltspice_number(p["C_F"]), windows=_LT_H_CAP)
            sheet.wire((cx + stub + 64, cy), (cx + 2 * stub + 64, cy))
            sheet.flag(cx + 2 * stub + 64, cy, p["b"] + "_" + p["ends"][1])
        y += 80 + max(row for _, row in spot) * 112 + 96

    for k in model["couplings"]:
        sheet.text(x_text, y, _ltspice_coupling_text(k), 2, directive=True)
        y += 32
    if model["couplings"]:
        y += 16
    for ln in notes:
        for row in textwrap.wrap(ln, 140):           # long notes run on to a second line
            sheet.text(x_text, y, row, 1)
            y += 24
    sheet.text(x_text, 48, title, 4)
    sheet.text(x_text, 96, subtitle, 2)
    return sheet


# One loop of a drawn coil: a half circle of radius 16 from (0, 0) down to
# (0, 32), in twelve straight segments. Arcs are avoided because their sweep
# direction is not the same in the symbol and schematic formats.
_LT_LOOP = ((0, 0), (5, 1), (8, 2), (12, 5), (14, 8), (15, 11), (16, 16),
            (15, 21), (14, 24), (12, 27), (8, 30), (5, 31), (0, 32))


def _ltspice_symbol_layout(model: dict) -> dict:
    """Pin positions of the symbol, shared by the symbol and the test bench.
    Windings stand in two columns around the core, primaries on the left;
    a single winding is drawn in line, IN pin above and OUT pin below."""
    left, right = _ltspice_rows(model)
    span, pitch, x_pin = 96, 160, 96
    pins = {}
    if len(model["windings"]) == 1:
        n = model["windings"][0]["name"]
        pins[n + "_IN"], pins[n + "_OUT"] = (0, -64), (0, 64)
        return {"inline": True, "pins": pins, "left": left, "right": right,
                "top": -64, "bottom": 64, "span": span, "pitch": pitch}
    rows = max(len(left), len(right))
    top = -(((rows - 1) * pitch + span) // 2 // 16 * 16)
    for column, x in ((left, -x_pin), (right, x_pin)):
        for row, w in enumerate(column):
            pins[w["name"] + "_IN"] = (x, top + row * pitch)
            pins[w["name"] + "_OUT"] = (x, top + row * pitch + span)
    return {"inline": False, "pins": pins, "left": left, "right": right,
            "top": top, "bottom": top + (rows - 1) * pitch + span,
            "span": span, "pitch": pitch}


def _ltspice_symbol(model: dict, name: str) -> str:
    """The part as a schematic symbol: coils with their phase dots on either
    side of a core, winding names and turns beside them. The dot is the IN
    terminal. LTspice finds <name>.asc beside the symbol and uses it as the
    circuit inside."""
    lay = _ltspice_symbol_layout(model)
    out = ["Version 4", "SymbolType BLOCK"]
    seg = lambda a, b: "LINE Normal %d %d %d %d" % (a[0], a[1], b[0], b[1])
    dot = lambda x, y: "CIRCLE Normal %d %d %d %d" % (x - 4, y - 4, x + 4, y + 4)

    def coil(x, y, toward):                           # three loops down from (x, y)
        pts = [(x + toward * px, y + 32 * k + py) for k in range(3) for px, py in _LT_LOOP]
        return [seg(a, b) for a, b in zip(pts[:-1], pts[1:]) if a != b]

    if lay["inline"]:
        w = model["windings"][0]
        out += coil(0, -48, 1)
        out += [seg((0, -64), (0, -48)), seg((0, 48), (0, 64))]
        out.append(dot(-12, -52))
        out += [seg((x, -56), (x, 56)) for x in (30, 42)]
        out.append("TEXT 60 8 Left 2 %s" % name)
        out.append("TEXT 60 36 Left 1 %dT" % w["turns"])
        out.append("WINDOW 0 60 -24 Left 2")
    else:
        for column, sign in ((lay["left"], -1), (lay["right"], 1)):
            for row, w in enumerate(column):
                y = lay["top"] + row * lay["pitch"]
                xa, xp = sign * 36, sign * 96         # coil axis, pins
                out += coil(xa, y, -sign)             # loops face the core
                out += [seg((xp, y), (xa, y)),
                        seg((xp, y + lay["span"]), (xa, y + lay["span"]))]
                out.append(dot(xa + sign * 12, y - 12))
        y_a, y_b = lay["top"] - 8, lay["bottom"] + 8
        out += [seg((x, y_a), (x, y_b)) for x in (-6, 6)]
        for column, sign in ((lay["left"], -1), (lay["right"], 1)):
            for row, w in enumerate(column):
                y = lay["top"] + row * lay["pitch"]
                out.append("TEXT %d %d Center 2 %s" % (sign * 68, y + 38, w["name"]))
                out.append("TEXT %d %d Center 1 %dT" % (sign * 68, y + 64, w["turns"]))
        out.append("TEXT 0 %d Top 2 %s" % (y_b + 12, name))
        out.append("WINDOW 0 0 %d Bottom 2" % (y_a - 12))
    order = 1
    for w in model["windings"]:
        for end in ("_IN", "_OUT"):
            out += ["PIN %d %d NONE 0" % lay["pins"][w["name"] + end],
                    "PINATTR PinName %s%s" % (w["name"], end),
                    "PINATTR SpiceOrder %d" % order]
            order += 1
    return "\r\n".join(out) + "\r\n"


_LT_BENCH_STOP_HZ = 100e6        # upper end of the test bench sweep
# v7.10.1: a commented linear sweep around each predicted resonance. The decade sweep
# steps over a peak that the DC resistances alone damp (2.3 % a step against a width
# of a few parts per million); this one covers 0.05 % either side in 4001 points.
_LT_LOCAL_SPAN = 5e-4
_LT_LOCAL_POINTS = 4001


def _ltspice_local_sweeps(expect: dict) -> list:
    """[(f0, '.ac lin ...', what)] for the resonances inside the bench sweep."""
    out = []
    for key, what in (("f_res_Hz", "the other windings floating"),
                      ("f_res_grounded_Hz", "RGND = 1u")):
        f0 = expect.get(key)
        if f0 and f0 <= _LT_BENCH_STOP_HZ and all(abs(f0 / g - 1.0) > 1e-6 for g, _, _ in out):
            out.append((f0, ".ac lin %d %s %s" % (_LT_LOCAL_POINTS,
                                                  ltspice_number(f0 * (1 - _LT_LOCAL_SPAN), 8),
                                                  ltspice_number(f0 * (1 + _LT_LOCAL_SPAN), 8)), what))
    return out


def _ltspice_charges(expect: dict) -> dict:
    """'163.376 pC' for each listed winding: the charge pushed into it per
    volt across the first, as a magnitude."""
    return {n: _ltspice_quantity(abs(q), "C") for n, q in expect["Q_grounded_C"].items()}


def _ltspice_charge_text(q: float) -> str:
    """v7.10.1: 'magnitude 129.312 pC (the charge itself is negative)'. The
    bench expression divides a current magnitude by 2 pi f, so it reads the
    size of the charge; the sign is the model's, stated beside it."""
    return "magnitude %s (the charge itself is %s)" % (
        _ltspice_quantity(abs(q), "C"), "negative" if q < 0 else "positive")


def _ltspice_two_leakage_levels(expect: dict) -> bool:
    """Several shorted windings: is the inductance while they share the
    current by resistance visibly above the high-frequency value?"""
    return expect.get("L_short_low_H", 0.0) > 1.01 * expect["L_short_H"]


def _ltspice_bench(model: dict, name: str) -> _LtSheet:
    """Test bench: the part, an AC source on the first winding and a load
    across every other winding that steps between open and shorted. The
    other windings float: each reaches ground only through RGND (1G), which
    can be set to 1u to ground their OUT terminals instead."""
    lay = _ltspice_symbol_layout(model)
    sheet = _LtSheet()
    bx, by = 640, 240 - lay["top"]
    sheet.block(name, bx, by, "X1")
    driven = model["windings"][0]["name"]
    others = len(model["windings"]) > 1

    def across(n, kind, inst, value, reach, label=False):
        """A two-pin part across winding n, 'reach' out from the symbol. Its
        label sits inside the loop it closes. The driven winding has its OUT
        side grounded; any other reaches ground through Rgnd_<winding>."""
        xi, yi = lay["pins"][n + "_IN"]
        xo, yo = lay["pins"][n + "_OUT"]
        xi, yi, xo, yo = bx + xi, by + yi, bx + xo, by + yo
        s = 1 if xi > bx else -1
        xs = xi + s * reach
        if label:
            xj = xi + s * 96
            sheet.wire((xi, yi), (xj, yi), (xs, yi))
            sheet.flag(xj, yi, n + "_IN")             # so V(<winding>_in) can be plotted
        else:
            sheet.wire((xi, yi), (xs, yi))
        head = (xs, yi + (yo - yi - 80) // 32 * 16)
        dx = {"voltage": 40, "res": 24}[kind] * -s    # label column, toward the symbol
        just = "Left" if s < 0 else "Right"
        ax = LTSPICE_PINS[kind][0][0]                 # pin column in the symbol's frame
        windows = ("0 %d 40 %s 2" % (ax + dx, just), "3 %d 76 %s 2" % (ax + dx, just))
        tail = sheet.part(kind, "R0", head, inst, value, windows=windows)
        sheet.wire((xs, yi), head)
        sheet.wire(tail, (xs, yo))
        sheet.wire((xo, yo), (xs, yo))
        if kind == "voltage":
            sheet.flag(xs, yo, "0")
        else:
            near, far, ground = xs + s * 48, xs + s * 128, xs + s * 192
            sheet.wire((xs, yo), (near, yo))
            sheet.part("res", "R90", (max(near, far), yo), "Rgnd_" + n, "{RGND}", windows=_LT_H_RES)
            sheet.wire((far, yo), (ground, yo), (ground, yo + 16))   # ground symbol clear of the labels
            sheet.flag(ground, yo + 16, "0")

    for w in model["windings"]:
        if w["name"] == driven:
            across(driven, "voltage", "V1", "AC 1", 240, label=True)
        else:
            across(w["name"], "res", "Rload_" + w["name"], "{RLOAD}", 176)

    x_text = min(v for wire in sheet.wires for v in (wire[0], wire[2])) - 96
    y = max(v for wire in sheet.wires for v in (wire[1], wire[3])) + 112
    for directive in ((".ac dec 100 1 %s" % ltspice_number(_LT_BENCH_STOP_HZ),)
                      + ((".step param RLOAD list 1G 1u", ".param RGND=1G") if others else ())):
        sheet.text(x_text, y, directive, 2, directive=True)
        y += 32
    expect = model["bench"]
    local = _ltspice_local_sweeps(expect)
    for _f0, line, _what in local:                # comments: one analysis runs at a time
        sheet.text(x_text, y, line, 2)
        y += 32
    y += 16
    ohm = lambda key: _ltspice_quantity(expect[key], "ohm")
    henry = lambda key: _ltspice_quantity(expect[key], "H")
    notes = ["Run it, then plot  -V(%s_in)/I(V1) : the impedance seen at %s. Set the left axis to "
             "Logarithmic to read ohms." % (driven.lower(), driven)]
    if others:
        shorted = ("RLOAD = 1u, the other windings shorted: a plateau at %s, the DC resistance "
                   "referred to %s, then " % (ohm("R_short_ohm"), driven))
        if _ltspice_two_leakage_levels(expect):
            shorted = [shorted + "the leakage inductance:",
                       "from %s while the shorted windings share the current by their resistances, "
                       "down to %s at the high end." % (henry("L_short_low_H"), henry("L_short_H"))]
        else:
            shorted = [shorted + "%s, the leakage inductance." % henry("L_short_H")]
        notes += ["RLOAD = 1G, the other windings open: %s at the low end (R_%s), then %s, the self "
                  "inductance of %s, up to the first resonance."
                  % (ohm("R_open_ohm"), driven, henry("L_open_H"), driven)] + shorted + [
                  "Below that plateau the magnetizing inductance shunts the reflected resistance "
                  "and the curve falls toward R_%s." % driven]
    else:
        notes += ["%s at the low end (R_%s), then %s, the inductance%s"
                  % (ohm("R_open_ohm"), driven, henry("L_open_H"),
                     ", up to the resonance with C_%s." % driven if "f_res_Hz" in expect
                     else ". The model holds no capacitance for this winding, so it shows no resonance.")]
    farad = lambda key: _ltspice_quantity(expect[key], "F")
    about = lambda key: "about %s%s" % (_ltspice_frequency(expect[key]),
                                        ", beyond this sweep" if expect[key] > _LT_BENCH_STOP_HZ else "")
    if others:
        notes += ["The other windings float: each OUT terminal reaches ground only through "
                  "RGND = 1G." + (" First resonance with them open: %s; below it %s shows %s."
                                  % (about("f_res_Hz"), driven, farad("C_open_F"))
                                  if "f_res_Hz" in expect else "")]
        if "f_res_grounded_Hz" in expect:
            same = "f_res_Hz" in expect and about("f_res_grounded_Hz") == about("f_res_Hz")
            notes += ["With  .param RGND=1u  every OUT terminal is grounded and that resonance %s "
                      "%s (%s shows %s below it)."
                      % ("stays at" if same else "sits at", about("f_res_grounded_Hz"),
                         driven, farad("C_grounded_F"))]
        if "Q_grounded_C" in expect:
            pushed = _ltspice_charges(expect)
            band = tuple(_ltspice_frequency(f) for f in expect["Q_band_Hz"])
            signed = expect["Q_grounded_C"]
            if len(pushed) == 1:
                (n, q), = signed.items()
                notes += ["Then  I(Rgnd_%s)/(2*pi*freq)  on the RLOAD = 1G trace reads the charge pushed "
                          "into %s per volt across %s: %s, between %s and %s."
                          % (n, n, driven, _ltspice_charge_text(q), band[0], band[1])]
            else:
                notes += ["Then  I(Rgnd_<winding>)/(2*pi*freq)  on the RLOAD = 1G trace reads the charge "
                          "pushed into that winding per volt across %s (%s), between %s and %s."
                          % (driven, ", ".join("%s %s" % (n, _ltspice_charge_text(q))
                                               for n, q in signed.items()), band[0], band[1])]
    elif "f_res_Hz" in expect:
        notes += ["Resonance: %s." % about("f_res_Hz")]
    if local:
        # v7.10.1: what the decade sweep shows at a resonance, and how to resolve it
        notes += ["A resonance of this model is damped by its DC resistances alone, so the peak is far "
                  "higher and narrower than the part's. 100 points per decade step over it: the height "
                  "this sweep shows there is a lower bound.",
                  "To resolve a peak, make a commented  .ac lin  line the analysis in place of  .ac dec  "
                  "(right-click each: SPICE directive, Comment): " + "; ".join(
                      "%s with %s" % (_ltspice_frequency(f0), what) for f0, _line, what in local) + "."]
    for ln in notes:
        sheet.text(x_text, y, ln, 1)
        y += 24
    sheet.text(x_text, 48, "%s test bench" % name, 4)
    sheet.text(x_text, 96, "Small-signal impedance of %s%s." % (
        driven, ", other windings open and then shorted" if others else ""), 2)
    return sheet


def _ltspice_basis(model):
    field = model.get("field")
    if field:
        return ("Device terminals, %s field L frozen at %g Hz (%s mesh), physical core faces. "
                "No external leads or catalog A_L cap." %
                (field["solver"], field["f_hz"], field["mesh"]))
    return ("Window-energy leakage, A_L %.6g nH/turn^2. No gap fringing correction, "
            "tab or external lead inductance." % model["A_L_nH"])


def ltspice_netlist(model: dict, name: str) -> str:
    """The same network as a subcircuit. Node order: IN, OUT of each winding."""
    ports = [w["name"] + end for w in model["windings"] for end in ("_IN", "_OUT")]
    out = ["* %s - equivalent circuit written by planar_magnetics_toolkit v%s" % (name, __version__),
           "* Same elements as %s.asc. Dot at first node of L_. " % name +
           _ltspice_basis(model) + " DC copper resistance only.",
           ".subckt %s %s" % (name, " ".join(ports))]
    for w in model["windings"]:
        n = w["name"]
        a, b = "N_%s_1" % n, "N_%s_2" % n
        out.append("R_%s %s_IN %s %s" % (n, n, a, ltspice_number(w["R_dc_ohm"])))
        if w["L_leak_H"]:
            out.append("Llk_%s %s %s %s Rser=0" % (n, a, b, ltspice_number(w["L_leak_H"])))
        else:
            b = a
        alone = "" if model["couplings"] else " Rser=0"
        value = ltspice_number(w["L_winding_H"], 12 if model.get("field") else 6)
        out.append("L_%s %s %s_OUT %s%s" % (n, b, n, value, alone))
        if w["C_across_F"]:
            out.append("C_%s %s_IN %s_OUT %s" % (n, n, n, ltspice_number(w["C_across_F"])))
    for p in model["pairs"]:
        out.append("%s %s_%s %s_%s %s" % (p["name"], p["a"], p["ends"][0], p["b"], p["ends"][1],
                                          ltspice_number(p["C_F"])))
    out += [_ltspice_coupling_text(k) for k in model["couplings"]]
    out.append(".ends %s" % name)
    return "\r\n".join(out) + "\r\n"


def export_ltspice(folder: str, d: Derived, plan: WindingPlan, stack: Stackup,
                   core: CoreDims = None, mat: dict = None,
                   material_grade: str = None, gap_mm: float = 0.0,
                   t_adh_um: float = 0.0, temp_C: float = 25.0,
                   name: str = None, leakage: str = "inductors",
                   core_name: str = None, capacitance: str = "network",
                   strays: bool = True, pcb_bottom_clearance_mm: float = None, *,
                   field_solver=None, field_f_hz=None, field_mesh="standard") -> dict:
    """Write an LTspice folder for this design and return what was written.

    <folder>/<name>.asc      the equivalent circuit, drawn out; also the
                             circuit inside the symbol
    <folder>/<name>.asy      the part as a schematic symbol, for use in a
                             converter schematic
    <folder>/<name>_tb.asc   test bench: impedance of the first winding
                             with the others open, then shorted
    <folder>/<name>.cir      the same network as a .subckt netlist
    <folder>/README.txt      element table and conventions

    See ltspice_model() for the circuit and what it leaves out.
    """
    folder = os.fspath(folder)
    name = ltspice_name(name or os.path.basename(os.path.normpath(folder)))
    if name.lower() in LTSPICE_PINS:             # <name>.asy would shadow the stock symbol
        raise ValueError("LTspice export: '%s' is the name of a stock LTspice symbol. "
                         "Choose another part name." % name)
    model = ltspice_model(d, plan, stack, core=core, mat=mat, gap_mm=gap_mm,
                          t_adh_um=t_adh_um, temp_C=temp_C, leakage=leakage,
                          capacitance=capacitance, strays=strays,
                          pcb_bottom_clearance_mm=pcb_bottom_clearance_mm,
                          field_solver=field_solver, field_f_hz=field_f_hz, field_mesh=field_mesh)
    ws = model["windings"]
    network = model["capacitance"] == "network"
    first = ws[0]["name"]
    several = len(ws) > 1
    spec = ", ".join("%s %dT x %d sheet%s" % (w["name"], w["turns"], w["parallel"],
                                             "" if w["parallel"] == 1 else "s") for w in ws)
    core_label = core_name or getattr(core, "name", None) or "core"
    subtitle = "Planar %s on %s%s: %s." % (
        plan.kind, core_label, ", " + material_grade if material_grade else "", spec)
    design = [_ltspice_basis(model), "Center gap %g mm, bondline %g um. DC resistance at %g C."
              % (gap_mm, t_adh_um, temp_C)]
    rules = []
    if model["form"] == "inductors" and several:
        rules.append("Each L_ winding inductor is turns^2 x A_L and they are all coupled at K = 1, "
                     "so L_%s is the magnetizing inductance seen from %s." % (first, first))
        rules.append("Each Llk_ inductor is the leakage inductance of its winding.")
    elif several:
        rules.append("Each L_ inductor is the self inductance of its winding. Leakage is carried "
                     "by the K factors.")
        if model["negative_star"] and model["requested_form"] == "inductors":
            rules.append("Separate leakage inductors were asked for, but the leakage star of this "
                         "stack has a negative leg (%s), so the K factors are used instead."
                         % ", ".join(model["negative_star"]))
        elif model.get("leakage_fallback") and model["requested_form"] == "inductors":
            # v7.10.1: three windings whose star is not passive at this inductance
            rules.append("Separate leakage inductors were asked for, but the leakage star of this "
                         "stack is not passive at this inductance (some currents would store "
                         "negative energy), so the window-field energy matrix is used and the K "
                         "factors carry it.")
        elif model.get("leakage_form") == "matrix" and model["requested_form"] == "inductors":
            rules.append("Separate leakage inductors were asked for, but %d windings have more "
                         "pair leakages than one inductor per winding can hold, so the K "
                         "factors are used instead." % len(model["names"]))
        if model.get("leakage_fallback") and model["requested_form"] != "inductors":
            rules.append("The leakage star of this stack is not passive at this inductance, so the "
                         "K factors come from the window-field energy matrix. The pair leakages "
                         "are the same.")
    if network and model["pairs"]:
        rules.append("The capacitors are one network: C_<winding> across each winding and, %s, "
                     "C_<a>i_<b>i, C_<a>i_<b>o, C_<a>o_<b>i and "
                     "C_<a>o_<b>o between their IN (i) and OUT (o) terminals."
                     % ("between every two windings" if model.get("strays")
                        else "for two windings that face each other"))
        rules.append("Together they hold the field energy of the stack with the voltage rising "
                     "linearly along every winding, so the charge that passes between windings "
                     "follows both winding voltages. A single value can be negative.")
        if model.get("strays"):
            rules.append("They include copper layers with one layer between them and the path "
                         "through the core, taken as floating: %.3g pF from the layers to the "
                         "core in all." % model["strays"]["core_total_pF"])
    elif model["pairs"] or any(w["C_across_F"] for w in ws):
        rules.append("Each C_ capacitor across a winding is its self capacitance." + (
            " C_<a>_<b> is the capacitance between two windings, lumped between their IN terminals."
            if model["pairs"] else ""))
    else:                                       # one turn: no copper at another potential to face
        rules.append("No capacitor is drawn: the model holds no capacitance for this winding.")
    rules.append("No core loss, no AC resistance, no dielectric loss, no saturation.")
    damping = ("With no AC resistance and no core loss the parasitic resonances are almost undamped: "
               "a transient run rings longer at them than the hardware does.")
    rules.append("The phase dot is the IN terminal. Written by planar_magnetics_toolkit v%s."
                 % __version__)

    files = {name + ".asc": _ltspice_model_sheet(model, name, subtitle, design + rules).render(),
             name + ".asy": _ltspice_symbol(model, name),
             name + "_tb.asc": _ltspice_bench(model, name).render(),
             name + ".cir": ltspice_netlist(model, name)}
    fmt = _ltspice_quantity

    def wrapped(lines):                         # README paragraphs, two-space indent
        return [row for ln in lines for row in textwrap.wrap(
            ln, 90, initial_indent="  ", subsequent_indent="  ")]
    readme = ["%s - LTspice export from Planar Magnetics Studio %s" % (name, __version__), "",
              "Open %s_tb.asc in LTspice and run it. Keep the files of this folder together." % name,
              "",
              "  %-18s the equivalent circuit, drawn out" % (name + ".asc"),
              "  %-18s the part as a schematic symbol (the dot is the IN terminal)" % (name + ".asy"),
              "  %-18s test bench: impedance of %s%s" % (
                  name + "_tb.asc", first, ", other windings open then shorted" if several else ""),
              "  %-18s the same network as a .subckt netlist" % (name + ".cir"),
              "",
              "To use the part in a converter schematic, copy %s.asy and %s.asc next to that" % (name, name),
              "schematic (or save the schematic in this folder) and place the symbol with F2.",
              "", "Design"] + wrapped([subtitle] + design) + ["", "Elements"]
    for w in ws:
        n = w["name"]
        readme.append("  R_%-10s %-14s DC resistance of %s at %g C" % (n, fmt(w["R_dc_ohm"], "ohm"), n, temp_C))
        if w["L_leak_H"]:
            readme.append("  Llk_%-8s %-14s leakage inductance of %s" % (n, fmt(w["L_leak_H"], "H"), n))
        readme.append("  L_%-10s %-14s %s" % (n, fmt(w["L_winding_H"], "H"),
                      "turns^2 x A_L, coupled at K = 1" if model["form"] == "inductors" and several
                      else ("self inductance of " + n if several else "inductance")))
        if w["C_across_F"]:
            readme.append("  C_%-10s %-14s %s" % (n, fmt(w["C_across_F"], "F"),
                          "across %s, part of the capacitor network" % n if network and several
                          else "self capacitance of " + n))
    for p in model["pairs"]:
        ends = (p["a"] + "_" + p["ends"][0], p["b"] + "_" + p["ends"][1])
        readme.append("  %-12s %-14s %s" % (p["name"], fmt(p["C_F"], "F"),
                      "between %s and %s" % ends if network
                      else "capacitance between %s and %s, at %s and %s" % ((p["a"], p["b"]) + ends)))
    for k in model["couplings"]:
        readme.append("  %-12s %-14s coupling of %s" % (k["name"], "1" if k["k"] == 1.0 else "%.12g" % k["k"],
                                                     " ".join(k["inductors"])))
    expect = model["bench"]
    readme += ["", "Test bench, impedance seen at %s" % first,
               "  %-34s %-14s then %s" % ("other windings open" if several else "low end, then slope",
                                          fmt(expect["R_open_ohm"], "ohm"), fmt(expect["L_open_H"], "H"))]
    if several:
        readme.append("  %-34s %-14s then %s" % ("other windings shorted (plateau)",
                                                 fmt(expect["R_short_ohm"], "ohm"),
                                                 fmt(expect["L_short_H"], "H")))
        if _ltspice_two_leakage_levels(expect):
            readme.append("  %-34s %-14s shorted windings sharing the current by resistance; "
                          "falls to the value above" % ("inductance just above the plateau",
                                                        fmt(expect["L_short_low_H"], "H")))
    about = lambda key: "about %s%s" % (_ltspice_frequency(expect[key]),
                                        " (beyond the bench sweep)" if expect[key] > _LT_BENCH_STOP_HZ else "")
    if "f_res_Hz" in expect:
        readme.append("  %-34s %s; below it %s shows %s%s"
                      % ("first resonance" + (", others open" if several else ""),
                         about("f_res_Hz"), first, fmt(expect["C_open_F"], "F"),
                         ", other windings floating" if several else ""))
    elif not several:
        readme.append("  %-34s none: the model holds no capacitance for this winding" % "resonance")
    if "f_res_grounded_Hz" in expect:
        readme.append("  %-34s %s; %s below it, every OUT terminal grounded"
                      % ("first resonance with RGND = 1u" if "f_res_Hz" not in expect
                         else "the same with RGND = 1u", about("f_res_grounded_Hz"),
                         fmt(expect["C_grounded_F"], "F")))
    if "Q_grounded_C" in expect:
        for n, q in expect["Q_grounded_C"].items():
            readme.append("  %-34s %s, read as I(Rgnd_%s)/(2*pi*freq) with RGND = 1u, others open, %s to %s"
                          % ("charge into %s per volt on %s" % (n, first), _ltspice_charge_text(q), n,
                             _ltspice_frequency(expect["Q_band_Hz"][0]),
                             _ltspice_frequency(expect["Q_band_Hz"][1])))
    local = _ltspice_local_sweeps(expect)
    if local:
        # v7.10.1: the sweep that resolves a resonance, and what the decade sweep shows there
        readme += wrapped([
            "At a resonance the 100 points per decade of the bench step over the peak, which the DC "
            "resistances alone damp: the height it shows there is a lower bound of the model's own "
            "peak, and the part's peak is lower again (AC resistance, core and dielectric loss). To "
            "resolve the model's peak, make the commented line in %s_tb.asc the analysis:" % name])
        readme += ["  %-34s %s" % (line, "around %s, %s" % (_ltspice_frequency(f0), what))
                   for f0, line, what in local]
    if several:
        readme += ["", "Capacitance seen from outside, as the Winding capacitance window reports it"]
        readme += ["  %-34s %s" % (w["name"] + ", other windings floating", fmt(w["C_self_F"], "F"))
                   for w in ws]
        readme += ["  %-34s %s" % ("%s to %s, each winding shorted" % pair, fmt(c, "F"))
                   for pair, c in model["C_pair_F"].items()]
        if model["C_iso_F"] > 0:
            readme.append("  %-34s %s" % ("primary side to secondary side", fmt(model["C_iso_F"], "F")))
    if network and model["pairs"] and model.get("strays"):
        cap_limits = ("The capacitor network comes from the plates of neighbouring layers, the "
                      "layers with one layer between them and the path through the core, with the "
                      "voltage rising linearly along each winding. The core is taken as floating: "
                      "tied to a chassis it adds a path to ground that is not shown. The first "
                      "resonance depends on what the other windings are tied to: the test bench "
                      "lets them float, and grounds their OUT terminals with RGND = 1u.")
    elif network and model["pairs"]:
        cap_limits = ("The capacitor network comes from the plates of neighbouring layers, with the "
                      "voltage rising linearly along each winding. Capacitance to the core is not "
                      "modelled, so a common-mode path through the core is not shown. The first "
                      "resonance depends on what the other windings are tied to: the test bench "
                      "lets them float, and grounds their OUT terminals with RGND = 1u.")
    elif not several:
        cap_limits = ("The self capacitance is the value the Winding capacitance window reports."
                      if ws[0]["C_across_F"] else None)
    else:
        cap_limits = ("The self and pair capacitances are the values the Winding capacitance window "
                      "reports, lumped at the terminals. How the charge between two windings divides "
                      "along the turns is not modelled, so common-mode cancellation between layers "
                      "is not shown, and the first resonance of the test bench depends on that "
                      "lumping and on which terminals are grounded.")
    readme += ["", "Conventions and limits"] + wrapped(rules + ([damping, cap_limits] if cap_limits else []) + [
        "Every winding needs a DC path to ground in the host schematic. For an isolated winding a "
        "large resistor from one terminal to ground is enough.",
        "LTspice adds a hidden 1 mohm in series with an inductor that is not named in a K "
        "statement, and a parallel damping resistance unless that is switched off under Tools > "
        "Settings > Hacks (Control Panel > Hacks! in LTspice XVII). The inductors here that would "
        "get the 1 mohm carry Rser=0."]) + [""]
    if model.get("field"):
        from planar_magnetics_inductance import field_report
        readme += ["Field calculation for reference only",
                   "These short-circuit values include AC copper loss. The exported circuit",
                   "uses DC resistors and fixed inductance, so its response can differ.",
                   "The broadband bench sweeps this fixed circuit, without refitting it.",
                   ""] + field_report(model["field"]).splitlines() + [""]
    files["README.txt"] = "\r\n".join(readme) + "\r\n"

    if os.path.exists(folder) and not os.path.isdir(folder):
        raise ValueError("LTspice export: '%s' exists and is not a folder" % folder)
    os.makedirs(folder, exist_ok=True)
    # v7.10.1: all five files are written beside their targets first and put in place
    # only when every one of them is ready, so a file that cannot be written (a folder
    # of that name, a read-only file, a character outside ASCII) leaves an earlier
    # export whole instead of half replaced.
    staged, written = [], []
    try:
        for fname, text in files.items():
            path = os.path.join(folder, fname)
            if os.path.isdir(path):
                raise ValueError("LTspice export: '%s' is a folder, so %s cannot be written. "
                                 "No file was changed." % (path, fname))
            if os.path.exists(path) and not os.access(path, os.W_OK):
                raise ValueError("LTspice export: '%s' cannot be replaced (read-only). "
                                 "No file was changed." % path)
            part = path + ".part"
            with open(part, "w", encoding="ascii", newline="") as fh:
                fh.write(text)
            staged.append((part, path))
        for part, path in staged:
            os.replace(part, path)
            written.append(path)
    finally:
        for part, _path in staged:
            if os.path.exists(part):
                os.remove(part)
    return {"folder": folder, "name": name, "files": written, "model": model}


# ------------------------------------------------------------------------------
# 5. MAIN
# ------------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description="Single-turn planar winding generator")
    defaults = Margins()
    # Core (defaults: ER23/3.6/13)
    p.add_argument("--bd",   nargs=2, type=float, default=[12.5, 0.25],
                   metavar=("NOM", "TOL"), help="core depth / outer-leg slot height, nominal and tolerance")
    p.add_argument("--din",  nargs=2, type=float, default=[8.0, 0.2],
                   metavar=("NOM", "TOL"), help="center hole dia nom tol")
    p.add_argument("--dout", nargs=2, type=float, default=[20.2, 0.4],
                   metavar=("NOM", "TOL"), help="winding window dia nom tol")
    p.add_argument("--a",    nargs=2, type=float, default=[23.2, 0.45],
                   metavar=("NOM", "TOL"), help="overall core width nom tol")
    p.add_argument("--c", type=float, default=17.5, metavar="MIN",
                   help="leg opening between the outer-leg tips, minimum (dim C); "
                        "a negative value means the core lists none")
    p.add_argument("--core-radius", nargs=2, type=float, default=[0.8, 0.8],
                   metavar=("OUTER", "TIP"), help="plan-view corner radii of the core half")
    p.add_argument("--cutout-radius-rec", type=float, default=None,
                   help="maker's recommended cut-out corner radius; default 0.6 for the "
                        "built-in ER23/3.6/13, otherwise none")
    # Margins
    p.add_argument("--pcb2core-bd",   type=float, default=defaults.pcb2core_bd)
    p.add_argument("--pcb2core-din",  type=float, default=defaults.pcb2core_din)
    p.add_argument("--pcb2core-dout", type=float, default=defaults.pcb2core_dout)
    p.add_argument("--pcb2core-a",    type=float, default=defaults.pcb2core_a)
    p.add_argument("--pcb2core-c",    type=float, default=defaults.pcb2core_c)
    p.add_argument("--pcb2core", type=float, default=None, metavar="MM",
                   help="global board cut-out margin: sets all five pcb2core values")
    p.add_argument("--cu2pcb-in",     type=float, default=defaults.cu2pcb_in)
    p.add_argument("--cu2pcb-out",    type=float, default=defaults.cu2pcb_out)
    p.add_argument("--cu2cu",         type=float, default=defaults.cu2cu)
    p.add_argument("--via-area-dia",  type=float, default=defaults.via_area_dia)
    p.add_argument("--cu2core-z",     type=float, default=defaults.cu2core_z)
    p.add_argument("--r-fillet-outer", type=float, default=None)
    p.add_argument("--r-round-inner",  type=float, default=None)
    p.add_argument("--slot-radius-mm", type=float, default=None,
                   help="outer-leg cut-out corner radius in mm (default: automatic, from the "
                        "datasheet cut-out or the core corner radius minus 0.2, "
                        "not below 0.25 where the core radius allows)")
    p.add_argument("--uncoated", action="store_true",
                   help="board without conformal coating: records the fact and, unless "
                        "--cu2cu is given, uses the 0.6 mm uncoated spacing")
    p.add_argument("--show-pcb", action="store_true",
                   help="draw the board perimeter, center-post hole and finished outer-leg slots")
    p.add_argument("--out", default="planar_coil.png")
    p.add_argument("--csv", action="store_true", help="also write outline CSV")
    p.add_argument("--no-core", action="store_true",
                   help="omit the core MMC overlay")
    p.add_argument("--no-annotate", action="store_true",
                   help="omit dimension callouts on the figure")
    args = p.parse_args()

    builtin = (args.bd, args.din, args.dout, args.a, args.c) == (
        [12.5, 0.25], [8.0, 0.2], [20.2, 0.4], [23.2, 0.45], 17.5)
    recommended = args.cutout_radius_rec
    if recommended is None and builtin and args.core_radius == [0.8, 0.8]:
        recommended = 0.6
    core = CoreDims(args.bd[0], args.bd[1], args.din[0], args.din[1],
                    args.dout[0], args.dout[1], args.a[0], args.a[1],
                    c_nom=None if args.c < 0 else args.c,
                    r_outer=args.core_radius[0], r_tip=args.core_radius[1],
                    cutout_radius_rec=recommended,
                    geometry_basis="datasheet" if builtin else "entered")
    cu2cu = args.cu2cu
    if args.uncoated and "--cu2cu" not in sys.argv:
        cu2cu = 0.6
    cut = {name: getattr(args, name) if args.pcb2core is None else args.pcb2core
           for name in ("pcb2core_bd", "pcb2core_din", "pcb2core_dout",
                        "pcb2core_a", "pcb2core_c")}
    m = Margins(**cut,
                cu2pcb_in=args.cu2pcb_in, cu2pcb_out=args.cu2pcb_out,
                cu2cu=cu2cu, conformal_coated=not args.uncoated,
                via_area_dia=args.via_area_dia,
                cu2core_z=args.cu2core_z,
                r_fillet_outer=args.r_fillet_outer,
                r_round_inner=args.r_round_inner, slot_radius_mm=args.slot_radius_mm)

    try:
        d = derive(core, m)
    except ValueError as exc:
        p.error(str(exc))
    print("Derived dimensions (mm):")
    print(f"  Outer-leg cut-outs: height {d.bd_pcb:.4f}, corner R{d.slot_radius_mm:.3f} "
          f"({d.slot_radius_basis})"
          + ("" if d.c_pcb is None else f", leg opening {d.c_pcb:.4f}"))
    print(f"  MMC core to cut-out: {d.core_fit_clearance_mm:.4f} mm at the {d.core_fit_at}, "
          f"target {d.core_fit_target_mm:.4f} mm "
          f"({'meets target' if d.core_fit_ok else 'below target'})")
    if d.core_fit_routed_mm is not None:
        print(f"  As routed, cutter of the corner radius R{d.slot_radius_mm:.2f}: "
              f"{d.core_fit_routed_mm:.4f} mm at the {d.core_fit_routed_at}")
    print(f"  PCB cutout : bd={d.bd_pcb}  din={d.din_pcb}  "
          f"dout={d.dout_pcb}  a={d.a_pcb}  c={d.c_pcb}")
    print(f"  Winding    : r_in_win={d.r_in_win}  r_out_win={d.r_out_win}  "
          f"track_width={d.r_out_win - d.r_in_win}")
    print(f"  Reference  : r_bd_win={d.r_bd_win}")
    print(f"  Tabs       : x=+/-[{d.half_slit}, {d.x_tab}]  "
          f"y_top={d.y_tab_top}  cap/fillet r={d.r_cap}")

    outline = build_outline(d)
    draw(d, outline, args.out, core=None if args.no_core else core,
         annotate=not args.no_annotate, show_pcb=args.show_pcb)
    print(f"Saved: {args.out}  ({len(outline)} outline points)")

    if args.csv:
        csv_path = args.out.rsplit('.', 1)[0] + "_outline.csv"
        np.savetxt(csv_path, outline, delimiter=",", header="x_mm,y_mm", comments="")
        print(f"Saved: {csv_path}")


if __name__ == "__main__":
    main()

"""Closed, solid foil rings for Maxwell's frequency-domain Eddy Current solver."""

import math

import planar_magnetics_toolkit as pm


def _before(src, start, end):
    """Copy a shared portion of the ordinary Eddy exporter (including start)."""
    begin = src.index(start)
    return src[begin:src.index(end, begin + len(start))].rstrip()


def _ring_network(plan, placements):
    """One independent electrical port per foil; parallel inside each series turn."""
    groups = pm.maxwell_group_names(plan)
    ports = {}
    joins = []
    for winding in plan.windings:
        group = groups[winding.name]
        turns = []
        for turn in range(1, winding.turns + 1):
            sheets = [p for p in placements if p.winding == winding.name and p.turn == turn]
            if len(sheets) != winding.parallel:
                raise ValueError("Incorrect foil count for %s turn %d" % (winding.name, turn))
            members = []
            for sheet in sheets:
                source = group if winding.turns == winding.parallel == 1 else "Source_L%02d" % (sheet.layer + 1)
                ports[sheet.layer] = source
                members.append(source)
            if len(members) == 1:
                turns.append(members[0])
            else:
                name = group if winding.turns == 1 else "%s_T%d" % (group, turn)
                joins.append((name, "Parallel", members))
                turns.append(name)
        if len(turns) > 1:
            joins.append((group, "Series", turns))
    return ports, joins


def ring_geometry(src, d, plan, stack, placements, sense):
    """Shared annular copper, signed coil sheets, insulation, core and region.

    Stop before excitation assignment. Matrix and external-circuit fixtures
    intentionally drive this same set of metal bodies differently.
    """
    cu = pm.CU_WEIGHTS_UM[stack.cu_weight] / 1000.
    colors = pm.winding_colors(plan)
    lines = [src[:src.index("\noEditor.CreatePolyline(")].rstrip(),
        '', '# Full annuli at the physical foil elevations. One independent solid winding per foil.']
    emit = lines.append
    attrs, _ = pm._maxwell_shape_writers(emit)
    solids = []
    for p in placements:
        name = "Foil_L%02d" % (p.layer + 1)
        solids.append(name)
        rgb = colors[p.winding].lstrip("#")
        color = "(%d %d %d)" % tuple(int(rgb[i:i+2], 16) for i in (0, 2, 4))
        for solid, radius, material in [(name, d.r_out_win, "PM_COPPER"), (name + "_Hole", d.r_in_win, "vacuum")]:
            emit('oEditor.CreateCylinder(["NAME:CylinderParameters", "XCenter:=", "0mm", "YCenter:=", "0mm", '
                 '"ZCenter:=", "%.9fmm", "Radius:=", "%.9fmm", "Height:=", "%.9fmm", '
                 '"WhichAxis:=", "Z", "NumSides:=", "0"], %s)' %
                 (p.z_mm, radius, cu, attrs(solid, color, material, "True")))
        emit('oEditor.Subtract(["NAME:Selections", "Blank Parts:=", "%s", "Tool Parts:=", "%s_Hole"], '
             '["NAME:SubtractParameters", "KeepOriginals:=", False])' % (name, name))
        # A +X normal on the -Y side points CCW, just like the baseline contact.
        # The +Y side uses the opposite circulation for the same sheet normal.
        y = -d.r_out_win if sense[p.winding] == 1 else d.r_in_win
        emit('oEditor.CreateRectangle(["NAME:RectangleParameters", "IsCovered:=", True, '
             '"XStart:=", "0mm", "YStart:=", "%.9fmm", "ZStart:=", "%.9fmm", '
             '"Width:=", "%.9fmm", "Height:=", "%.9fmm", "WhichAxis:=", "X"], %s)' %
             (y, p.z_mm, d.r_out_win-d.r_in_win, cu, attrs("Section_L%02d" % (p.layer+1), "(255 255 0)", "vacuum", "True")))

    emit(_before(src, "# PCB dielectric block", "# subtract windings + vias"))
    emit('oEditor.Subtract(["NAME:Selections", "Blank Parts:=", "PCB", "Tool Parts:=", %r], '
         '["NAME:SubtractParameters", "KeepOriginals:=", True])' % ",".join(solids))
    emit(_before(src, "# Core assembly:", "# 1 mm terminal pins"))
    emit(_before(src, "oEditor.CreateRegion(", 'oModule = oDesign.GetModule("BoundarySetup")'))
    emit('oModule = oDesign.GetModule("BoundarySetup")')
    return lines, solids


def ring_script(src, d, plan, stack, *, I_primary_A=1.0, **kwargs):
    """Build a standalone annular-foil script using the same PCB, core and setup as src.

    The operating-point-independent matrix is acquired on individual rings, then
    reduced electrically inside Maxwell. Its report predicts balanced terminal
    copper loss even when the parallel foils carry unequal, phase-shifted currents.
    The raw field solution uses a single ring as the explicitly identified source.
    """
    if not math.isfinite(I_primary_A) or I_primary_A <= 0:
        raise ValueError("The comparison current must be finite and positive.")
    placements = sorted(pm.assemble_stack3d(d, plan, stack)[0], key=lambda p: p.layer)
    ports, joins = _ring_network(plan, placements)
    groups = pm.maxwell_group_names(plan)
    sense, phase = pm.maxwell_drive_phases(d, plan, stack)
    first_primary = plan.of_role("primary")[0].name
    reference = next(p.layer for p in placements if p.winding == first_primary)
    lines, solids = ring_geometry(src, d, plan, stack, placements, sense)
    emit = lines.append
    emit("# The matrix solver excites each layer independently. The displayed field is the")
    emit("# raw %s basis excitation; inspect winding-port loss in the reduced report." % ports[reference])
    for p in placements:
        label = "L%02d" % (p.layer+1)
        port = ports[p.layer]
        emit('oModule.AssignWindingGroup(["NAME:%s", "Type:=", "Current", "IsSolid:=", True, '
             '"Current:=", "%gA", "Resistance:=", "0ohm", "Inductance:=", "0nH", '
             '"Voltage:=", "0mV", "ParallelBranchesNum:=", "1", "Phase:=", "0deg"])' %
             (port, I_primary_A if p.layer == reference else 0.))
        emit('oModule.AssignCoilTerminal(["NAME:CT_%s", "Objects:=", ["Section_%s"], '
             '"Conductor number:=", "1", "Point out of terminal:=", False])' % (label, label))
        emit('oModule.AddWindingTerminals("%s", ["CT_%s"])' % (port, label))
    emit('oParam = oDesign.GetModule("MaxwellParameterSetup")')
    entries = [["NAME:MatrixEntry", "Source:=", ports[p.layer]] for p in placements]
    emit("oParam.AssignMatrix(%r)" % ["NAME:Matrix1", ["NAME:MatrixEntry"] + entries])
    for name, connection, members in joins:
        emit('oParam.AddReduceOp("Matrix1", "Windings", %r)' % [
            "NAME:" + name, "Type:=", "Join in " + connection, "Sources:=", ",".join(members)])

    emit(_before(src, 'oAnalysis = oDesign.GetModule("AnalysisSetup")', "# eddy effects"))
    eddy = [["NAME:Data", "Object Name:=", name, "Eddy Effect:=", name in solids,
             "Displacement Current:=", name in solids] for name in solids + ["PCB", "CORE_BOT", "CORE_TOP", "Region"]]
    emit("oModule.SetEddyEffect(%r)" % ["NAME:Eddy Effect Setting", ["NAME:EddyEffectVector"] + eddy])
    # The shared setup includes any material-specific core-loss choice and the exact sweep.
    edit = src.index('oAnalysis.EditSetup("Setup1"')
    emit(src[src.index("# core loss ", src.index("# eddy effects")):src.index("\n", edit)].rstrip())

    context = ["Context:=", "Matrix1", "PointCount:=", 1001, "Matrix:=", "Windings"] if joins else [
        "Context:=", "Matrix1", "Domain:=", "Sweep"]
    emit("# Winding ports: " + ", ".join("%s=%s" % (groups[w.name], w.name) for w in plan.windings))
    emit("oProject.Save()")  # A reporter error must leave the fully configured model available.
    emit('oReport = oDesign.GetModule("ReportSetup")')
    names = [groups[w.name] for w in plan.windings]
    for title, traces in [
            ("Winding R", ["R(%s,%s)" % (a,b) for a in names for b in names]),
            ("Winding L", ["L(%s,%s)" % (a,b) for a in names for b in names]),
            ("Balanced copper loss", [pm.maxwell_balanced_power_expression(plan, phase, I_primary_A)])]:
        create = ('oReport.CreateReport(%r, "EddyCurrent", "Data Table", "Setup1 : LastAdaptive", %r, '
                  '["Freq:=", ["All"]], %r)' % (title, context, ["X Component:=", "Freq", "Y Component:=", traces]))
        if title == "Balanced copper loss":
            emit("try:")
            emit("    " + create)
            emit("except Exception as error:")
            emit('    oDesktop.AddMessage(oProject.GetName(), oDesign.GetName(), 1, '
                 '"Balanced copper loss report unavailable. Use the Winding R table: " + str(error))')
        else:
            emit(create)
    emit("oEditor.FitAll()")
    emit("oProject.Save()")
    return "\n".join(lines) + "\n"

# -*- coding: utf-8 -*-
"""Read conduction paths and excitations from the active Maxwell 3D design.

Use Tools > Run Script, including after a failed validation. This standalone
IronPython script only reads the design and writes to Message Manager.
"""


def _sheet_ids(design):
    # GetBoundaryAssignment can return either object IDs or face IDs.
    # Do not activate an editor just to translate IDs into sheet names.
    ids = {}
    try:
        ed = design.GetActiveEditor()
        if ed:
            for name in ed.GetObjectsInGroup("Sheets") or []:
                ids[str(ed.GetObjectIDByName(name))] = name
                for face in ed.GetFaceIDs(name) or []:
                    ids[str(face)] = name
    except Exception:
        pass  # Raw IDs are still useful when no modeler window is active.
    return ids


def _properties(design, name):
    """Read only properties exposed by this release for this excitation."""
    values = []
    try:
        folder = design.GetChildObject("Excitations")
        if name not in list(folder.GetChildNames() or []):
            return values
        source = folder.GetChildObject(name)
        keys = source.GetPropNames() or []
    except Exception:
        return values
    for key in keys:
        if "/" in key or not any(s in key.lower() for s in
                                 ("current", "voltage", "potential", "model", "phase", "ground")):
            continue
        try:
            values.append(u"%s = %s" % (key, source.GetPropValue(key)))
        except Exception:
            continue
    return values


def report(design, note):
    """Return the native path-to-objects map. Never infer paths from numbering."""
    paths = {}
    try:
        if not design or design.GetDesignType() != "Maxwell 3D":
            note("PATH No active Maxwell 3D design. Select a built design and try again.")
            return paths
        label = design.GetName().split(";")[-1]
        boundary = design.GetModule("BoundarySetup")
    except Exception as exc:
        note(u"PATH Maxwell 3D design unavailable. %s" % exc)
        return paths
    try:
        names = list(boundary.GetConductionPaths() or [])
        if not names:
            note(u"PATH %s No paths returned. Check Excitations > Conduction Paths > Show Conduction Paths." % label)
        for name in names:
            try:
                objects = list(boundary.GetConductionPathObjects(name) or [])
                paths[name] = objects
                note(u"PATH %s %s = %s" % (label, name, u", ".join(objects) or "no objects returned"))
            except Exception as exc:
                note(u"PATH %s %s objects unavailable. %s" % (label, name, exc))
    except Exception as exc:
        note(u"PATH %s Path list unavailable. %s" % (label, exc))

    try:
        sources = list(boundary.GetExcitations() or [])
        if not sources:
            note(u"SOURCE %s No excitations returned." % label)
            return paths
        sheets = _sheet_ids(design)
        for name, kind in zip(sources[::2], sources[1::2]):
            try:
                ids = [str(i) for i in boundary.GetBoundaryAssignment(name) or []]
                items = [u"%s (ID %s)" % (sheets[i], i) if i in sheets else i for i in ids]
                assignment = u", ".join(items) or "no assignment IDs returned"
            except Exception as exc:
                assignment = u"assignment unavailable. %s" % exc
            details = u", ".join([assignment] + _properties(design, name))
            note(u"SOURCE %s %s (%s) %s" % (label, name, kind, details))
    except Exception as exc:
        note(u"SOURCE %s Excitation details unavailable. %s" % (label, exc))
    return paths


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    try:
        project = oDesktop.GetActiveProject()
        active = project.GetActiveDesign() if project else None
    except Exception:
        active = None
    report(active, lambda line: oDesktop.AddMessage("", "", 0, line))

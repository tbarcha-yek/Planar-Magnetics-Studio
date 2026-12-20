# -*- coding: utf-8 -*-
"""Isolated job storage and AEDT ownership guards from the Extreme campaign."""
from __future__ import division
from contextlib import contextmanager
import os, sys, io, json, time, tempfile
from os.path import join, basename
IRON = sys.platform == "cli" or (os.name == "nt" and "IronPython" in sys.version)


def stamp():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def message(desktop, level, text):
    try:
        desktop.AddMessage("", "", level, u"ER23 2B   "+text)
    except Exception:
        pass


@contextmanager
def queue_lock(path):
    # OS-level exclusion releases automatically even after a crashed process.
    if IRON:
        from System.IO import File, FileAccess, FileMode, FileShare
        try:
            f = File.Open(path, FileMode.OpenOrCreate, FileAccess.ReadWrite,
                          getattr(FileShare, "None"))
        except Exception as exc:
            raise RuntimeError(u"Queue busy or lock inaccessible. %s" % exc)
        try:
            yield
        finally:
            f.Dispose()
    else:
        with open(path,"a+b") as f:
            try:
                if os.name == "nt":
                    import msvcrt
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except (IOError,OSError):
                raise RuntimeError("Another ER23 queue holds the lock.")
            yield


def projects(desktop):
    return set((u"%s"%v).lower() for v in (desktop.GetProjectList() or []))


def close_owned(desktop, root, before, log):
    # Only discard temporary calculator changes in a project this run created.
    name = basename(root)
    try:
        p = desktop.GetActiveProject()
        if (name.lower() in before or not p or p.GetName()!=name or
                canonical(p.GetPath()) != canonical(root)):
            log("No matching active batch project to close.")
            return
        desktop.CloseProjectNoForce(name)
        if name.lower() in projects(desktop):
            log("CHECK Project stayed open. No force-close attempted.")
    except Exception as exc:
        log(u"CHECK Could not close the generated project. %s" % exc)


def errors(desktop, name, log):
    try:
        return [u"%s"%v for v in (desktop.GetMessages(name, "", 2) or [])]
    except Exception as exc:
        log(u"CHECK Message Manager unavailable. %s"%exc)
        return None


def new_errors(before, after):
    # Duplicate messages can be meaningful. Subtract only the old occurrences.
    new = list(after or [])
    for old in before or []:
        if old in new:
            new.remove(old)
    return new


def solve(design):
    # native.build verifies the design has exactly one setup, Setup1.
    # Both entry points block by default. Never repeat a solve on an exception.
    try:
        analyze = design.Analyze
    except AttributeError:
        analyze = None
    return analyze("Setup1") if analyze is not None else design.AnalyzeAll()


def publish(src, dest):
    """Replace a finished report in one operation on the same volume."""
    if hasattr(os,"replace"):
        os.replace(src,dest)
    elif IRON and os.path.exists(dest):
        from System.IO import File
        File.Replace(src,dest,None)
    else:
        os.rename(src,dest)


def load(path):
    with io.open(path,"r",encoding="utf-8-sig") as f:
        return json.loads(f.read())


def write(path, text, mode="w"):
    with io.open(path, mode, encoding="utf-8") as f:
        f.write(u"%s" % text)


def save(path, obj):
    write(path, json.dumps(obj, sort_keys=True, indent=2, allow_nan=False)+"\n")


def csv(path, rows):
    def quote(value):
        s = u"" if value is None else u"%s" % value
        if any(c in s for c in (u'"', u',', u'\r', u'\n')):
            return u'"'+s.replace(u'"',u'""')+u'"'
        return s
    write(path, u"".join(u",".join(quote(x) for x in row)+u"\n" for row in rows))


def canonical(path):
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def checked_design(p, root, spec):
    """Check the exact project handle that the caller will operate on."""
    if (not p or canonical(p.GetPath()) != canonical(root) or p.GetName() != basename(root)
            or not os.path.isfile(join(root,basename(root)+".aedt"))):
        raise ValueError("Activate the original project in its generated folder.")
    d = p.GetActiveDesign()
    if not d or d.GetName().split(";")[-1] != spec["design"]:
        raise ValueError("Activate "+spec["design"]+" and try again.")
    return d


def active(desktop, root, spec):
    return checked_design(desktop.GetActiveProject(),root,spec)


def atomic(path, function, obj):
    fd, tmp = tempfile.mkstemp(prefix="tmp_", dir=os.path.dirname(path))
    os.close(fd)
    try:
        function(tmp, obj)
        publish(tmp,path)
    finally:
        if os.path.isfile(tmp):
            os.remove(tmp)

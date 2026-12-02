# -*- coding: utf-8 -*-
import io, traceback
OUT = r"C:\Users\Admin\three-arm-desktop\plc\_dev_tree.txt"
PROJ = r"C:\Users\Admin\three-arm-desktop\plc\备份_261020_20261110.project"
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s)+u"\n"); f.flush()
def walk(o, ind, depth):
    for c in o.get_children(False):
        try: nm=c.get_name()
        except Exception: nm=u"<err>"
        w(ind+nm)
        if depth<4: walk(c, ind+u"  ", depth+1)
try:
    try: flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    except Exception: flags = 3
    proj=projects.open(PROJ, None, None, None, True, flags, False)
    walk(proj, u"", 0)
    w(u"DONE")
    proj.close()
except Exception:
    w(u"ERR\n"+unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

# -*- coding: utf-8 -*-
import io, traceback
OUT = r"C:\Users\Admin\three-arm-desktop\plc\_at_test.txt"
PROJ = r"C:\Users\Admin\three-arm-desktop\plc\备份_261020_20261110.project"
f = io.open(OUT, "w", encoding="utf-8")
def w(s):
    f.write(unicode(s)+u"\n"); f.flush()
def find_obj(root,name):
    for c in root.get_children(False):
        try:
            if c.get_name()==name: return c
        except Exception: pass
        r=find_obj(c,name)
        if r is not None: return r
    return None
DECL = u"""VAR_GLOBAL
    tBit       AT %MX0.0 : BOOL;
    tBits      AT %MX0.0 : ARRAY[0..7] OF BOOL;
    tWord      AT %MW0 : WORD;
    tWords     AT %MW0 : ARRAY[0..7] OF WORD;
    tDWord     AT %MD0 : DWORD;
    tDWords    AT %MD0 : ARRAY[0..7] OF DWORD;
END_VAR"""
try:
    try: flags = VersionUpdateFlags.NoUpdates | VersionUpdateFlags.SilentMode
    except Exception: flags = 3
    proj=projects.open(PROJ, None, None, None, True, flags, False)
    app=proj.active_application
    o=find_obj(app,"TEST_AT_GVL")
    if o is None:
        o=app.create_gvl("TEST_AT_GVL")
    o.textual_declaration.replace(DECL)
    w(u"WROTE")
    proj.save()
    app.build()
    w(u"BUILT")
    for cat in system.get_message_categories():
        for s in system.get_messages(cat):
            ss=unicode(s)
            if u"reflect" in ss: continue
            w(ss)
    w(u"===DONE===")
    proj.close()
except Exception:
    w(u"ERR\n"+unicode(traceback.format_exc()))
f.close()
import clr
clr.AddReference("System")
from System import Environment
Environment.Exit(0)

lines = [
    '@echo off',
    r'cd /d C:\Users\Admin\three-arm-desktop\plc',
    r'"E:\LeadSys Studio\CODESYS\Common\LeadSys Studio.exe" --profile="LeadSysStudio V3.5 SP15 Patch 4" --runscript="C:\Users\Admin\three-arm-desktop\plc\_mfix10.py"',
]
with open(r'C:\Users\Admin\three-arm-desktop\plc\_run_mfix10.bat', 'w', newline='\r\n') as f:
    f.write('\r\n'.join(lines) + '\r\n')
print('bat written')

from pathlib import Path
import ctypes
import json
import platform
import shutil

class MemoryStatus(ctypes.Structure):
    _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong),('total_phys',ctypes.c_ulonglong),
              ('avail_phys',ctypes.c_ulonglong),('total_page',ctypes.c_ulonglong),('avail_page',ctypes.c_ulonglong),
              ('total_virtual',ctypes.c_ulonglong),('avail_virtual',ctypes.c_ulonglong),('avail_extended',ctypes.c_ulonglong)]

root=Path(__file__).resolve().parents[1]
memory=MemoryStatus();memory.length=ctypes.sizeof(memory)
ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory))
candidates=[Path(r'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe'),Path(r'C:\Program Files\VMware\VMware Workstation\vmrun.exe')]
info={'os':platform.platform(),'python':platform.python_version(),
      'ram_gib':round(memory.total_phys/2**30,1),'available_ram_gib':round(memory.avail_phys/2**30,1),
      'free_disk_gib':round(shutil.disk_usage(root).free/2**30,1),
      'hypervisor_tools':[str(p) for p in candidates if p.is_file()],
      'docker_cli':bool(shutil.which('docker')),
      'note':'Read-only inventory. No BIOS, network, hypervisor or power settings changed.'}
(root/'.local/host-readiness.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(info,ensure_ascii=False,indent=2))

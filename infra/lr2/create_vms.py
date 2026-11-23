"""Create new course VMs only; never modify pre-existing machines."""
from pathlib import Path
import hashlib,json,subprocess,sys,io,uuid,argparse
import pycdlib
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

root=Path(__file__).resolve().parents[2]; local=root/'.local'; vmroot=local/'vms'
cfg=json.loads((root/'infra/lr2/topology.json').read_text(encoding='utf8'))
image=local/'images/noble-server-cloudimg-amd64.vmdk'
expected=cfg['image_sha256']
if hashlib.sha256(image.read_bytes()).hexdigest()!=expected:
 raise SystemExit('Image hash mismatch')
sums=(local/'images/SHA256SUMS').read_text()
if not any(expected in s and 'noble-server-cloudimg-amd64.vmdk' in s for s in sums.splitlines()):
 raise SystemExit('Published hash mismatch')
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--plan',action='store_true',help='Validate image and list targets without changing files')
args=parser.parse_args()
targets=[vmroot/s['name'] for s in cfg['stands']]
if args.plan:
 for target in targets:print(str(target)+(' [exists; creation will be refused]' if target.exists() else ' [new]'))
 raise SystemExit(0)
for target in targets:
 if target.exists():raise SystemExit('Existing VM folder; refusing any changes: '+str(target))
ssh=local/'ssh'
if (ssh/'known_hosts').exists():raise SystemExit('Existing trust file; use a separate fresh project copy.')
manager=Path(r'C:\Program Files (x86)\VMware\VMware Workstation\vmware-vdiskmanager.exe')
if not manager.is_file():raise SystemExit('VMware Workstation disk manager not found.')
ssh.mkdir(exist_ok=True)
instance=uuid.uuid4().hex

def key(path):
 if path.exists():k=serialization.load_ssh_private_key(path.read_bytes(),password=None)
 else:
  k=Ed25519PrivateKey.generate()
  path.write_bytes(k.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.OpenSSH,serialization.NoEncryption()))
 pubkey=k.public_key().public_bytes(serialization.Encoding.OpenSSH,serialization.PublicFormat.OpenSSH).decode()
 path.with_suffix('.pub').write_text(pubkey+'\n',encoding='ascii')
 return pubkey

client=ssh/'vershina_lab';pub=key(client)
known=[]
for s in cfg['stands']:
 name=s['name'];folder=vmroot/name;folder.mkdir(parents=True,exist_ok=True)
 hostkey=ssh/f'{name}_host_ed25519';hostpub=key(hostkey)
 known.append(s['address']+' '+' '.join(hostpub.split()[:2]))
 hostprivate=hostkey.read_text()
 userdata=f'''#cloud-config
hostname: {s['hostname']}
manage_etc_hosts: true
timezone: Europe/Moscow
disable_root: true
ssh_pwauth: false
users:
  - name: lab
    gecos: Vershina Lab Operator
    groups: [sudo]
    sudo: ALL=(ALL) NOPASSWD:ALL
    shell: /bin/bash
    lock_passwd: true
    ssh_authorized_keys:
      - {pub}
ssh_keys:
  ed25519_private: |
{''.join('    '+line+chr(10) for line in hostprivate.splitlines())}  ed25519_public: {hostpub}
package_update: true
package_upgrade: false
packages:
  - open-vm-tools
  - git
  - python3-venv
  - python3-pip
  - postgresql
  - postgresql-client
  - curl
  - iputils-ping
  - rsync
write_files:
  - path: /etc/vershina-stand
    permissions: '0644'
    content: {name.upper()}
  - path: /etc/motd
    content: |
      VERSHINA | {name.upper()} | {s['address']} | LR2
      Ubuntu Server 24.04 LTS; isolated PostgreSQL.
runcmd:
  - [systemctl, enable, --now, postgresql]
  - [systemctl, enable, --now, open-vm-tools]
  - [install, -d, -o, lab, -g, lab, /srv/vershina]
  - [sh, -c, 'echo LR2_BOOTSTRAP_READY > /var/lib/vershina-ready']
final_message: 'Vershina {name.upper()}: cloud-init finished after $UPTIME seconds'
'''
 # Fixed MACs allow network setup independent of Linux interface discovery order.
 tail={'test':'51','stage':'52','prod':'53'}[name]
 wan=f'00:50:56:10:26:{tail}';lan=f'00:50:56:20:26:{tail}'
 network=f'''version: 2
ethernets:
  wan0:
    match:
      macaddress: "{wan}"
    set-name: wan0
    dhcp4: true
    dhcp6: false
  lan0:
    match:
      macaddress: "{lan}"
    set-name: lan0
    addresses: [{s['address']}/24]
    dhcp4: false
    dhcp6: false
'''
 iso=pycdlib.PyCdlib();iso.new(interchange_level=3,joliet=3,vol_ident='cidata')
 for filename,content in [('user-data',userdata),('meta-data',json.dumps({'instance-id':f'vershina-{name}-{instance}','local-hostname':s['hostname']})),('network-config',network)]:
  data=content.encode();iso.add_fp(io.BytesIO(data),len(data),iso_path='/'+filename.upper().replace('-','_')+';1',joliet_path='/'+filename)
 iso.write(str(folder/'seed.iso'));iso.close()
 vmx=f'''.encoding = "UTF-8"
config.version = "8"
virtualHW.version = "19"
pciBridge0.present = "TRUE"
pciBridge4.present = "TRUE"
pciBridge4.virtualDev = "pcieRootPort"
pciBridge4.functions = "8"
pciBridge5.present = "TRUE"
pciBridge5.virtualDev = "pcieRootPort"
pciBridge5.functions = "8"
pciBridge6.present = "TRUE"
pciBridge6.virtualDev = "pcieRootPort"
pciBridge6.functions = "8"
pciBridge7.present = "TRUE"
pciBridge7.virtualDev = "pcieRootPort"
pciBridge7.functions = "8"
displayName = "Vershina {name.upper()}"
guestOS = "ubuntu-64"
firmware = "efi"
uefi.secureBoot.enabled = "FALSE"
memsize = "{s['memory_mb']}"
numvcpus = "{s['cpus']}"
cpuid.coresPerSocket = "2"
scsi0.present = "TRUE"
scsi0.virtualDev = "lsilogic"
scsi0:0.present = "TRUE"
scsi0:0.fileName = "system.vmdk"
sata0.present = "TRUE"
sata0:0.present = "TRUE"
sata0:0.deviceType = "cdrom-image"
sata0:0.fileName = "seed.iso"
sata0:0.startConnected = "TRUE"
ethernet0.present = "TRUE"
ethernet0.connectionType = "nat"
ethernet0.virtualDev = "e1000"
ethernet0.addressType = "static"
ethernet0.address = "{wan}"
ethernet1.present = "TRUE"
ethernet1.connectionType = "custom"
ethernet1.vnet = "VMnet2"
ethernet1.virtualDev = "e1000"
ethernet1.addressType = "static"
ethernet1.address = "{lan}"
usb.present = "FALSE"
sound.present = "FALSE"
svga.autodetect = "TRUE"
mks.enable3d = "FALSE"
tools.syncTime = "TRUE"
uuid.action = "create"
msg.autoAnswer = "TRUE"
isolation.tools.copy.disable = "TRUE"
isolation.tools.paste.disable = "TRUE"
'''
 target=folder/f'vershina-{name}.vmx'
 if target.exists():raise RuntimeError('VM config already exists; refusing to overwrite '+str(target))
 subprocess.run([str(manager),'-r',str(image),'-t','0',str(folder/'system.vmdk')],check=True)
 subprocess.run([str(manager),'-x',str(s['disk_gb'])+'GB',str(folder/'system.vmdk')],check=True)
 target.write_text(vmx,encoding='utf8',newline='\n')
print('Created three VM configurations and NoCloud seed ISOs; private keys remain local.')
(ssh/'known_hosts').write_text('\n'.join(known)+'\n',encoding='ascii',newline='\n')

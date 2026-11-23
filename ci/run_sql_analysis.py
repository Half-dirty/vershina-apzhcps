"""Run the real pgspot analyzer on every source SQL file, never execute SQL."""
from pathlib import Path
import json,re,subprocess,sys,tempfile
from schema_tools import normalize_schema

root=Path('/src');excluded={'.git','.local','.venv','reports','staticfiles','__pycache__'}
files=[path for path in root.rglob('*.sql') if not excluded.intersection(path.relative_to(root).parts)]
results=[];failed=not files
for path in sorted(files):
    if path.is_symlink() or not path.resolve().is_relative_to(root):
        raise RuntimeError('SQL source escaped the checked-out directory.')
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',suffix='.sql') as source:
        source.write(normalize_schema(path.read_text(encoding='utf8')));source.flush()
        process=subprocess.run(['pgspot',source.name],capture_output=True,text=True,check=False)
    output=process.stdout+'\n'+process.stderr
    summary=re.search(r'Errors:\s*(\d+)\s+Warnings:\s*(\d+)\s+Unknown:\s*(\d+)',output)
    counts=tuple(map(int,summary.groups())) if summary else None
    rejected=counts is None or bool(counts[0] or counts[2]) or process.returncode not in [0,1]
    if process.returncode and counts==(0,0,0):rejected=True
    failed=failed or rejected
    results.append({'file':str(path.relative_to(root)),'return_code':process.returncode,
                    'errors':counts[0] if counts else None,'warnings':counts[1] if counts else None,
                    'unknown':counts[2] if counts else None,'blocked':rejected,'output':output.strip()})
report={'tool':'pgspot','version':'0.9.4','files':len(results),'failed':failed,
        'normalization':'Only pg_dump transport headers and restrict nonce removed; SQL retained',
        'results':results}
Path('/out/sql-security.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print('pgspot:',len(results),'SQL files; blocked='+str(failed))
for result in results:print(result['file'],result['errors'],result['warnings'],result['unknown'])
sys.exit(1 if failed else 0)

"""Normalize only pg_dump transport headers; preserve SQL structure."""
from pathlib import Path
import hashlib,sys

def normalize_schema(text):
    headers=('-- PostgreSQL database dump','-- Dumped from database version ',
             '-- Dumped by pg_dump version ','-- Started on ','-- Completed on ')
    lines=[]
    for line in text.replace('\r\n','\n').splitlines():
        if line.startswith(('\\restrict ','\\unrestrict ')):continue
        if any(line.startswith(prefix) for prefix in headers):continue
        lines.append(line)
    return '\n'.join(lines).strip('\n')+'\n'

def schema_hash(text):
    return hashlib.sha256(normalize_schema(text).encode()).hexdigest()

if __name__=='__main__':
    source=Path(sys.argv[1]).read_text(encoding='utf8')
    if len(sys.argv)>2 and sys.argv[2]=='--hash':print(schema_hash(source))
    else:sys.stdout.write(normalize_schema(source))

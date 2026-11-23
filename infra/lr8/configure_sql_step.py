"""Install one required SQL runner with explicitly supplied TeamCity access."""
from pathlib import Path
import importlib.util

def main():
    source=Path(__file__).resolve().parents[1]/'lr4/configure_teamcity.py'
    spec=importlib.util.spec_from_file_location('teamcity_setup',source)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    api=module.api;path='buildTypes/id:Vershina_Container/steps'
    name='pgspot: безопасность SQL'
    steps=api('GET',path).get('step',[])
    existing=next((step for step in steps if step['name']==name),None)
    data={'name':name,'type':'simpleRunner','properties':module.properties({
        'use.custom.script':'true','script.content':'sh ci/sql-security.sh','teamcity.step.mode':'default'})}
    if existing:api('PUT',path+'/'+existing['id'],data)
    else:api('POST',path,data)
    steps=api('GET',path)['step']
    sql=next(step for step in steps if step['name']==name)
    rest=[step for step in steps if step['name']!=name]
    index=next(i for i,step in enumerate(rest) if step['name'].startswith('Docker'))
    ordered=rest[:index]+[sql]+rest[index:]
    api('PUT',path,{'step':[{k:v for k,v in step.items() if k in ['id','name','type','properties','disabled']} for step in ordered]})
    print('Added required SQL security runner before build/publication/delivery.')

if __name__=='__main__':main()

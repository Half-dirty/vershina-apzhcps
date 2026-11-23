"""Add two required analysis runners using explicitly supplied credentials."""
from pathlib import Path
import importlib.util

def main():
    source=Path(__file__).resolve().parents[1]/'lr4/configure_teamcity.py'
    spec=importlib.util.spec_from_file_location('teamcity_setup',source)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    api=module.api;path='buildTypes/id:Vershina_Container/steps'
    steps=api('GET',path).get('step',[])
    ids=[]
    for name,script in [('Bandit: безопасность Python','sh ci/bandit.sh'),('Gitleaks: поиск секретов','sh ci/gitleaks.sh')]:
        existing=next((step for step in steps if step['name']==name),None)
        data={'name':name,'type':'simpleRunner','properties':module.properties({
            'use.custom.script':'true','script.content':script,'teamcity.step.mode':'default'})}
        if existing:
            api('PUT',path+'/'+existing['id'],data);ids.append(existing['id'])
        else:
            ids.append(api('POST',path,data)['id'])
    # Place security gates before Docker build/publication and STAGE delivery.
    order=ids+[step['id'] for step in steps if step['id'] not in ids]
    current={step['id']:step for step in api('GET',path)['step']}
    preserved=[{key:value for key,value in current[identifier].items()
                if key in ['id','name','type','properties','disabled']} for identifier in order]
    api('PUT',path,{'step':preserved})
    print('Configured required Bandit and Gitleaks gates before build and delivery.')

if __name__=='__main__':main()

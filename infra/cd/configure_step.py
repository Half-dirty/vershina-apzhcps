"""Add the STAGE runner with explicitly supplied TeamCity credentials."""
from pathlib import Path
import importlib.util

def main():
    source=Path(__file__).resolve().parents[1]/'lr4/configure_teamcity.py'
    spec=importlib.util.spec_from_file_location('teamcity_setup',source)
    api_module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api_module)
    api=api_module.api
    path='buildTypes/id:Vershina_Container/steps'
    name='Доставка dev на STAGE'
    script='case "$BUILD_BRANCH" in dev|refs/heads/dev|\'<default>\') sh ci/deploy-stage.sh ;; *) echo "STAGE delivery skipped for this branch" ;; esac'
    data={'name':name,'type':'simpleRunner','properties':api_module.properties({
        'use.custom.script':'true','script.content':script,'teamcity.step.mode':'default'})}
    steps=api('GET',path).get('step',[])
    existing=next((step for step in steps if step['name']==name),None)
    if existing:
        api('PUT',path+'/'+existing['id'],data)
    else:
        api('POST',path,data)
    print('Configured restricted STAGE runner after successful build.')

if __name__=='__main__':main()

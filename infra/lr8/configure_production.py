"""Configure bounded LR8 pipelines with explicitly supplied administrator access.

No log inspection, role changes, secret/key installation or stand operations.
PROD starts paused until the reviewed release reaches the prod Git branch.
"""
from pathlib import Path
import importlib.util

def main():
    source=Path(__file__).resolve().parents[1]/'lr4/configure_teamcity.py'
    spec=importlib.util.spec_from_file_location('tc_production',source)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    api,p=module.api,module.properties
    main='buildTypes/id:Vershina_Container'
    api('PUT',main+'/parameters/env.BUILD_ID','%teamcity.build.id%',text=True)
    # PROD is now handled by its dedicated configuration, with the same gates.
    triggers=api('GET',main+'/triggers')['trigger']
    for trigger in triggers:
        if trigger['type']=='vcsTrigger':
            values={row['name']:row.get('value','') for row in trigger['properties']['property']}
            values['branchFilter']='+:*\n-:prod'
            api('PUT',main+'/triggers/'+trigger['id'],{'type':'vcsTrigger','properties':p(values)})
    api('PUT',main+'/settings/branchFilter','+:*\n-:prod',text=True)
    roots=api('GET','vcs-roots').get('vcs-root',[])
    if not any(root['id']=='Vershina_Prod_Git' for root in roots):
        api('POST','vcs-roots',{'id':'Vershina_Prod_Git','name':'Вершина / prod','vcsName':'jetbrains.git',
            'project':{'id':'Vershina'},'properties':p({
                'url':'git@github.com:Half-dirty/vershina-apzhcps.git','branch':'refs/heads/prod',
                'teamcity:branchSpec':'+:refs/heads/prod','authMethod':'PRIVATE_KEY_FILE',
                'privateKeyPath':'/run/vershina/repo-key','username':'git',
                'ignoreKnownHosts':'false','submoduleCheckout':'IGNORE'})})
    configurations=api('GET','buildTypes').get('buildType',[])
    exists=any(item['id']=='Vershina_Production' for item in configurations)
    steps=[('Bandit: безопасность Python','sh ci/bandit.sh'),
        ('Gitleaks: проверка секретов','sh ci/gitleaks.sh'),
        ('pgspot: безопасность SQL','sh ci/sql-security.sh'),
        ('Docker → PostgreSQL-тесты → публикация prod','sh ci/build.sh'),
        ('PROD: сравнение схем и резервная копия','python3 ci/database_delivery.py prod backup'),
        ('PROD: проверка копии восстановлением','python3 ci/database_delivery.py prod verify'),
        ('PROD: применение проверенных миграций','python3 ci/database_delivery.py prod migrate'),
        ('PROD: доставка и проверка приложения','python3 ci/database_delivery.py prod deploy')]
    data={'id':'Vershina_Production','name':'PROD: схема, резервная копия и приложение',
        'description':'Только prod; те же проверки качества, затем backup/restore-check/migrate/deploy.',
        'project':{'id':'Vershina'},'paused':True,
        'settings':p({'checkoutMode':'ON_SERVER','artifactRules':'reports/** => reports','maxRunningBuilds':'1'}),
        'parameters':p({'env.BUILD_NUMBER':'%build.number%','env.BUILD_ID':'%teamcity.build.id%',
            'env.BUILD_BRANCH':'%teamcity.build.branch%','env.BUILD_REVISION':'%build.vcs.number%'}),
        'vcs-root-entries':{'vcs-root-entry':[{'id':'Vershina_Prod_Git','vcs-root':{'id':'Vershina_Prod_Git'}}]},
        'steps':{'step':[{'name':name,'type':'simpleRunner','properties':p({
            'use.custom.script':'true','script.content':script,'teamcity.step.mode':'default'})} for name,script in steps]},
        'triggers':{'trigger':[{'type':'vcsTrigger','properties':p({'branchFilter':'+:<default>\n+:prod',
            'enableQueueOptimization':'true','quietPeriodMode':'USE_CUSTOM','quietPeriod':'30'})}]},
        'features':{'feature':[{'type':'xml-report-plugin','properties':p({
            'xmlReportParsing.reportType':'junit','xmlReportParsing.reportDirs':'reports/tests.xml'})}]}}
    if not exists:
        try:api('POST','buildTypes',data)
        except RuntimeError:
            # TeamCity 2026.2 may report a REST serialization error after the
            # complete configuration was persisted. Read and verify below;
            # never retry creation or silently replace an existing pipeline.
            if not any(item['id']=='Vershina_Production' for item in api('GET','buildTypes').get('buildType',[])):
                raise
    actual=api('GET','buildTypes/id:Vershina_Production/steps').get('step',[])
    selected=[(item['name'],next((value.get('value','') for value in item['properties']['property'] if value['name']=='script.content'),'')) for item in actual]
    if selected!=steps:raise RuntimeError('Existing PROD steps differ from the prepared workflow; no replacement performed.')
    api('PUT','buildTypes/id:Vershina_Production/paused','true',text=True)
    print('Prepared paused PROD pipeline and globally unique image identities; user roles unchanged.')

if __name__=='__main__':main()

"""Configure the private course TeamCity through its documented REST API.

Run only after a human has accepted the license and created the administrator.
Authentication is supplied through environment variables, never command arguments.
"""
from pathlib import Path
import base64
import json
import os
import secrets
import urllib.error
import urllib.request

ROOT=Path(__file__).resolve().parents[2]
URL=os.environ.get('TEAMCITY_URL','http://192.168.26.51:8111').rstrip('/')
token=os.environ.get('TEAMCITY_TOKEN')
if token:
    AUTH='Bearer '+token
else:
    credential=os.environ.get('TEAMCITY_ADMIN_USER','')+':'+os.environ['TEAMCITY_ADMIN_PASSWORD']
    AUTH='Basic '+base64.b64encode(credential.encode()).decode()

def api(method,path,data=None,text=False):
    body=None if data is None else (data.encode() if text else json.dumps(data).encode())
    request=urllib.request.Request(URL+'/app/rest/'+path,body,method=method,
        headers={'Authorization':AUTH,'Accept':'text/plain' if text else 'application/json',
                 'Content-Type':'text/plain' if text else 'application/json'})
    try:
        with urllib.request.urlopen(request,timeout=90) as response:
            raw=response.read()
            if not raw:return None
            try:return json.loads(raw)
            except json.JSONDecodeError:return raw.decode()
    except urllib.error.HTTPError as error:
        # Never expose an error body which may contain authentication parameters.
        detail=error.read().decode(errors='replace')
        hidden=[AUTH,os.environ.get('TEAMCITY_ADMIN_PASSWORD',''),os.environ.get('TEAMCITY_TOKEN','')]
        if isinstance(data,dict):hidden.extend(str(value) for key,value in data.items() if 'password' in key.lower() or 'token' in key.lower())
        for value in hidden:
            if value:detail=detail.replace(value,'[redacted]')
        raise RuntimeError(f'TeamCity REST {method} {path.split("?")[0]}: HTTP {error.code}; {detail[:1200]}') from None

def properties(values):
    return {'property':[{'name':key,'value':value} for key,value in values.items()]}

def configure():
    users=api('GET','users').get('user',[])
    if not any(user.get('username')=='admin' for user in users):
        raise SystemExit('Create the administrator in the first-start wizard before running setup.')
    auth_settings=api('GET','server/authSettings')
    projects=api('GET','projects').get('project',[])
    if not any(project['id']=='Vershina' for project in projects):
        api('POST','projects',{'id':'Vershina','name':'Вершина','parentProject':{'locator':'id:_Root'},
                             'description':'Индивидуальный проект Кузнецова Н. В., 241-326'})
    if not any(user.get('username')=='nikita' for user in users):
        private=ROOT/'.local';private.mkdir(exist_ok=True)
        access={'username':'nikita','password':secrets.token_urlsafe(24),'url':URL}
        path=private/'teamcity-personal.json'
        if path.exists():access=json.loads(path.read_text())
        user_data={'username':access['username'],'password':access['password'],
                   'name':'Кузнецов Никита Владимирович'}
        # Preserve the server's existing authorization mode. Professional defaults
        # to simple mode; only one course project exists on this private server.
        if auth_settings.get('perProjectPermissions'):
            user_data['roles']={'role':[{'roleId':'PROJECT_DEVELOPER','scope':'p:Vershina'}]}
        api('POST','users',user_data)
        path.write_text(json.dumps(access,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        if os.name!='nt':path.chmod(0o600)
    roots=api('GET','vcs-roots').get('vcs-root',[])
    if not any(root['id']=='Vershina_Git' for root in roots):
        api('POST','vcs-roots',{'id':'Vershina_Git','name':'Half-dirty / vershina-apzhcps','vcsName':'jetbrains.git',
            'project':{'id':'Vershina'},'properties':properties({
                'url':'git@github.com:Half-dirty/vershina-apzhcps.git','branch':'refs/heads/dev',
                'teamcity:branchSpec':'+:refs/heads/*','authMethod':'PRIVATE_KEY_FILE',
                'privateKeyPath':'/run/vershina/repo-key','username':'git',
                'ignoreKnownHosts':'false','submoduleCheckout':'IGNORE'})})
    builds=api('GET','buildTypes').get('buildType',[])
    if not any(build['id']=='Vershina_Container' for build in builds):
        api('POST','buildTypes',{'id':'Vershina_Container','name':'Сборка и проверка Docker','project':{'id':'Vershina'},
            'description':'Все ветки: Docker и PostgreSQL-тесты; только dev/prod: Docker Hub',
            'settings':properties({'checkoutMode':'ON_SERVER','artifactRules':'reports/** => reports','maxRunningBuilds':'1'}),
            'parameters':properties({'env.BUILD_NUMBER':'%build.number%','env.BUILD_ID':'%teamcity.build.id%','env.BUILD_BRANCH':'%teamcity.build.branch%',
                                     'env.BUILD_REVISION':'%build.vcs.number%'}),
            'vcs-root-entries':{'vcs-root-entry':[{'id':'Vershina_Git','vcs-root':{'id':'Vershina_Git'}}]},
            'steps':{'step':[{'id':'BuildAndTest','name':'Docker → PostgreSQL-тесты → публикация dev/prod',
                 'type':'simpleRunner','properties':properties({'use.custom.script':'true','script.content':'sh ci/build.sh',
                                                               'teamcity.step.mode':'default'})}]},
            'triggers':{'trigger':[{'id':'VcsChanges','type':'vcsTrigger','properties':properties({
                'branchFilter':'+:*','enableQueueOptimization':'true','quietPeriodMode':'USE_CUSTOM','quietPeriod':'30'})}]},
            'features':{'feature':[{'id':'JUnitReport','type':'xml-report-plugin','properties':properties({
                'xmlReportParsing.reportType':'junit','xmlReportParsing.reportDirs':'reports/tests.xml'})}]}})
    print('TeamCity project, one personal user, read-only VCS root and all-branch build configuration prepared.')

if __name__=='__main__':configure()

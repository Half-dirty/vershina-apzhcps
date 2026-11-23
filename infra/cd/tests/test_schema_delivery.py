"""Refusal tests for the privileged migration boundary, without Docker/SSH."""
from pathlib import Path
import importlib.util,json
from unittest.mock import Mock
import pytest

spec=importlib.util.spec_from_file_location('schema_delivery',Path(__file__).resolve().parents[1]/'vershina_schema.py')
delivery=importlib.util.module_from_spec(spec);spec.loader.exec_module(delivery)
REVISION='a'*40
TAG='ci-50-'+REVISION

def allowed(name='0003_climber_phone'):
    model,field,kind,length=delivery.ALLOWED_FIELDS[name]
    return {'app':'club','name':name,'backwards':False,'operations':[{
        'operation':'AddField','model':model,'name':field,'field_type':kind,'max_length':length,'null':True}]}

@pytest.mark.parametrize('message',['schema extra','migrate dev','backup '+TAG+' '+'b'*40+' '+'c'*64+' '+'d'*64,
    'migrate '+TAG+' '+REVISION+' '+'c'*64+' '+'d'*64+'; id'])
def test_invalid_database_requests_refused(message):
    with pytest.raises(ValueError):delivery.parse_request(message,'PROD')

@pytest.mark.parametrize('change',[
    {'app':'auth'},{'backwards':True},{'name':'0004_unknown'},
    {'operations':[{'operation':'RunSQL'}]},
    {'operations':[{**allowed()['operations'][0],'null':False}]},
])
def test_only_approved_nullable_forward_fields_allowed(change):
    with pytest.raises(ValueError):delivery.validate_plan([{**allowed(),**change}])

def test_exact_approved_two_change_plan_accepted():
    delivery.validate_plan([allowed('0002_ascentgroup_note'),allowed()])

def test_schema_drift_refused_before_backup(tmp_path):
    (tmp_path/'.local').mkdir()
    source='CREATE TABLE a (id integer);\n'
    digest=delivery.schema_hash(source)
    client=delivery.DatabaseDelivery(tmp_path,'STAGE',Mock(return_value=source),Mock())
    client.dump=Mock(return_value='CREATE TABLE a (id bigint);\n')
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(delivery,'SCHEMAS',{digest})
        with pytest.raises(ValueError,match='changed since comparison'):
            client.backup(TAG,REVISION,digest,digest)
    assert not list((tmp_path/'.local/backups').glob('*.dump'))

def test_unverified_backup_refuses_migration(tmp_path):
    (tmp_path/'.local').mkdir()
    client=delivery.DatabaseDelivery(tmp_path,'PROD',Mock(),Mock())
    client.contract=Mock();client.load_receipt=Mock(return_value=(None,{'verified':False},None))
    client.application=Mock()
    with pytest.raises(ValueError,match='verified backup'):
        client.migrate(TAG,REVISION,'a'*64,'b'*64)
    client.application.assert_not_called()

def test_dump_nonce_changes_do_not_hide_sql_changes():
    source='-- PostgreSQL database dump\n\\restrict abc\nCREATE TABLE a (id integer);\n\\unrestrict abc\n'
    assert delivery.schema_hash(source)==delivery.schema_hash(source.replace('abc','def'))
    assert delivery.schema_hash(source)!=delivery.schema_hash(source.replace('integer','bigint'))

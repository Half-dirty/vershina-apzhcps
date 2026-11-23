"""Protocol checks do not connect to SSH, Docker or a real course database."""
from pathlib import Path
import gzip
import importlib.util
import io
import json
import tarfile
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('receiver',Path(__file__).resolve().parents[1]/'receiver.py')
receiver=importlib.util.module_from_spec(spec);spec.loader.exec_module(receiver)
REVISION='a'*40
TAG='ci-17-'+REVISION
TEMP_ROOT=Path(__file__).resolve().parents[3]/'.local/cd-protocol-tests'
TEMP_ROOT.mkdir(parents=True,exist_ok=True)
tempfile.tempdir=str(TEMP_ROOT)

class SafeTemporaryDirectory(tempfile.TemporaryDirectory):
    def __enter__(self):
        folder=super().__enter__()
        if not Path(folder).resolve().is_relative_to(TEMP_ROOT.resolve()):
            raise RuntimeError('Test cleanup path escaped its intended directory.')
        return folder

def image_archive(repo_tag,oci_tag=None):
    data=io.BytesIO()
    with tarfile.open(fileobj=data,mode='w') as archive:
        content={'manifest.json':[{'RepoTags':[repo_tag]}],
                 'index.json':{'manifests':[{'annotations':{
                     'io.containerd.image.name':'docker.io/'+(oci_tag or repo_tag),
                     'org.opencontainers.image.ref.name':(oci_tag or repo_tag).split(':')[-1]}}]}}
        for name,value in content.items():
            blob=json.dumps(value).encode();entry=tarfile.TarInfo(name);entry.size=len(blob)
            archive.addfile(entry,io.BytesIO(blob))
    return io.BytesIO(gzip.compress(data.getvalue()))

class DeliveryProtocol(unittest.TestCase):
    def test_valid_tag_must_match_revision(self):
        self.assertEqual(receiver.validate('deploy '+TAG+' '+REVISION,'STAGE'),('deploy',TAG,REVISION))
        with self.assertRaises(ValueError):receiver.validate('deploy '+TAG+' '+'b'*40,'STAGE')

    def test_no_shell_or_file_transfer_commands(self):
        for request in ['sh','sftp','scp -t /tmp','load dev','deploy '+TAG+' '+REVISION+'; id','status extra','load ../../postgres','load '+TAG+' extra']:
            with self.subTest(request=request),self.assertRaises(ValueError):receiver.validate(request,'STAGE')
        with self.assertRaises(ValueError):receiver.validate('status','TEST')

    def test_database_tag_is_refused_before_docker(self):
        with SafeTemporaryDirectory() as folder,patch.object(receiver,'ROOT',Path(folder)),patch.object(receiver,'command') as docker:
            with self.assertRaises(ValueError):receiver.load_image(TAG,image_archive('postgres:16'))
            docker.assert_not_called()

    def test_hidden_oci_tag_is_also_refused(self):
        with SafeTemporaryDirectory() as folder,patch.object(receiver,'ROOT',Path(folder)),patch.object(receiver,'command') as docker:
            with self.assertRaises(ValueError):receiver.load_image(TAG,image_archive(receiver.REPOSITORY+':'+TAG,'postgres:16'))
            docker.assert_not_called()

    def test_oversized_archive_is_refused_before_docker(self):
        with SafeTemporaryDirectory() as folder,patch.object(receiver,'ROOT',Path(folder)),patch.object(receiver,'MAX_ARCHIVE_BYTES',64),patch.object(receiver,'command') as docker:
            with self.assertRaises(ValueError):receiver.load_image(TAG,image_archive(receiver.REPOSITORY+':'+TAG))
            docker.assert_not_called()

    def test_only_checked_application_can_be_loaded(self):
        with SafeTemporaryDirectory() as folder,patch.object(receiver,'ROOT',Path(folder)),patch.object(receiver,'command',side_effect=['loaded','10001:10001']) as docker:
            result=receiver.load_image(TAG,image_archive(receiver.REPOSITORY+':'+TAG))
            self.assertTrue(result['validated']);self.assertEqual(docker.call_count,2)

if __name__=='__main__':unittest.main()

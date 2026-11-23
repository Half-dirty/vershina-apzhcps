"""Explicit one-time setup; credentials are accepted on stdin, never arguments."""
import json,sys
from django.contrib.auth import get_user_model
from django.core.management import BaseCommand,CommandError,call_command
from django.db import transaction
from club.models import Mountain

class Command(BaseCommand):
    help='Initialize a new stand from JSON on stdin; preserve existing users and records.'

    def handle(self,*args,**options):
        try:
            data=json.load(sys.stdin)
            username=data['username']
            password=data['password']
        except (ValueError,KeyError,TypeError):
            raise CommandError('Expected JSON with username and password on stdin.') from None
        if not isinstance(username,str) or not isinstance(password,str) or len(password)<12:
            raise CommandError('A username and password of at least 12 characters are required.')
        with transaction.atomic():
            users=get_user_model()
            if not users.objects.filter(username=username).exists():
                users.objects.create_user(username=username,password=password)
            if data.get('with_demo',False) and not Mountain.objects.exists():
                call_command('seed_demo')
        self.stdout.write('Stand initialized; existing accounts and records preserved.')

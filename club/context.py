from django.conf import settings

def environment(request):
    return {'app_env': settings.APP_ENV, 'app_version': settings.APP_VERSION}


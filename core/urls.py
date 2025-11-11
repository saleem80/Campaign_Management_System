from django.contrib import admin
from django.urls import path, include
from django.http import JsonResponse


def api_root(request):
    api_endpoints = {
        'message': 'Welcome to Campaign Management API',
        'version': '1.0',
        'endpoints': {
            'campaigns_crud': '/api/v1/campaigns/',
            'available_discounts': '/api/v1/campaigns/available/',
            'admin': '/admin/',
        },
        'notes': 'This API is intentionally minimal per assignment criteria.'
    }
    return JsonResponse(api_endpoints, json_dumps_params={'indent': 2})


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/', api_root, name='api-root'),
    path('', include('campaigns.urls')),
]

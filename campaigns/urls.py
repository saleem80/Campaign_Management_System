from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CampaignViewSet

# Create a router and register only required viewsets
router = DefaultRouter()
router.register(r'campaigns', CampaignViewSet, basename='campaign')

# The API URLs are now determined automatically by the router
urlpatterns = [
    path('api/v1/', include(router.urls)),
]
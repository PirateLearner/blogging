from django.urls import include, path
from rest_framework import routers

from blogging.rest.urls import router as blogging_router
from . import views

router = routers.DefaultRouter()
router.register(r'users/current', views.CurrentUserView, basename='user-current')
router.register(r'users', views.UsersView, basename='user')

# Extend router with blogging REST endpoints
router.registry.extend(blogging_router.registry)

urlpatterns = [
    path('', include(router.urls)),
    path('api-auth/', include('rest_framework.urls')),
]

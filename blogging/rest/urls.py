from django.urls import include, path
from rest_framework import routers

from blogging.rest import views

router = routers.SimpleRouter()
router.register(r'content', views.BlogContentViewSet, basename='rest-content')
router.register(r'sections', views.BlogParentViewSet, basename='rest-sections')
router.register(r'content-types', views.BlogContentTypeViewSet, basename='rest-content-types')

urlpatterns = [
    path('', include(router.urls)),
]

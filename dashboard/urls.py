from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/production/', include('production.urls')),
    path('api/distribution/', include('distribution.urls')),
]

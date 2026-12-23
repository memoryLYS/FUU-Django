"""config URL Configuration"""
from django.contrib import admin
from django.conf.urls.i18n import i18n_patterns
from django.urls import path, include

urlpatterns = [
    path('i18n/', include('django.conf.urls.i18n')),
    # 其他不受语言前缀影响的路由放这里，比如 admin
]

urlpatterns += i18n_patterns(
    # 你的首页、登录、样品等需要带 /zh-hans/ /en/ 前缀的路由
    path('', include('samples.urls')),
)


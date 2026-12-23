from django.urls import path

from . import views
from django.utils.translation import gettext_lazy as _
app_name = 'samples'

urlpatterns = [
    # 登录 / 登出
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # 看板
    path('', views.dashboard, name='dashboard'),

    # 样品查询与增删改
    path('samples/', views.sample_list, name='sample_list'),
    path('samples/create/', views.sample_create, name='sample_create'),
    path('samples/<int:pk>/edit/', views.sample_update, name='sample_update'),
    path('samples/<int:pk>/delete/', views.sample_delete, name='sample_delete'),
    path('projects/create/', views.project_create, name='project_create'),

    # 出入库
    path('stock/in/', views.stock_in, name='stock_in'),
    path('stock/out/', views.stock_out, name='stock_out'),
    path('stock/logs/', views.stock_logs, name='stock_logs'),

    # 用户管理（仅管理员）
    path('users/', views.user_list, name='user_list'),
    path('users/create/', views.user_create, name='user_create'),
    path('users/<int:pk>/edit/', views.user_update, name='user_update'),
    path('users/<int:pk>/delete/', views.user_delete, name='user_delete'),

    path('manage/projects/create/', views.project_manage_create, name='project_manage_create'),
    path('manage/projects/<int:pk>/delete/', views.project_manage_delete, name='project_manage_delete'),
    path('manage/locations/create/', views.location_manage_create, name='location_manage_create'),
    path('manage/locations/<int:pk>/delete/', views.location_manage_delete, name='location_manage_delete'),
    # Excel 导入导出
    path('import/', views.excel_import, name='excel_import'),
    path('export/', views.excel_export, name='excel_export'),
]

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _
from .models import Location, Project, Sample, StockLog, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'role', 'display_name', 'is_active', 'is_staff', 'is_superuser')
    list_filter = ('role', 'is_active', 'is_staff', 'is_superuser')
    fieldsets = BaseUserAdmin.fieldsets + (
        (_('角色信息'), {'fields': ('role', 'display_name')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        (_('角色信息'), {'fields': ('role', 'display_name')}),
    )
    search_fields = ('username', 'display_name')


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('name', 'description', 'created_at')
    search_fields = ('name', 'description')
    ordering = ('name',)


@admin.register(Sample)
class SampleAdmin(admin.ModelAdmin):
    list_display = ('sn', 'project', 'stage', 'sku', 'cfg', 'dut', 'location',
                    'source', 'operator', 'date', 'status')
    list_filter = ('project', 'stage', 'location', 'source', 'status')
    search_fields = ('sn', 'sku', 'dut', 'operator', 'project__name')
    date_hierarchy = 'date'
    autocomplete_fields = ('project',)
    ordering = ('-date', '-id')


@admin.register(StockLog)
class StockLogAdmin(admin.ModelAdmin):
    list_display = ('sample', 'type', 'operator_name', 'from_location',
                    'to_location', 'created_at')
    list_filter = ('type',)
    search_fields = ('sample__sn', 'operator_name')
    date_hierarchy = 'created_at'

@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ('name', 'created_at')
    search_fields = ('name',)

import json

from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from .models import PushDevice, Visit


@admin.register(Visit)
class VisitAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'ip', 'location_display', 'method', 'path', 'status_code',
                    'client', 'visitor_type', 'notified')
    list_filter = ('is_bot', 'is_new_visitor', 'device', 'country', 'method', 'status_code', 'notified', 'created_at')
    search_fields = ('ip', 'path', 'user_agent', 'city', 'country', 'referer', 'visitor_id', 'isp')
    date_hierarchy = 'created_at'
    list_per_page = 100
    readonly_fields = [f.name for f in Visit._meta.fields] + ['headers_pretty', 'same_visitor', 'map_link']
    exclude = ('headers',)
    fieldsets = (
        ('Request', {'fields': ('created_at', 'method', 'full_url', 'path', 'query_string', 'status_code',
                                'response_ms', 'is_secure', 'username')}),
        ('Visitor', {'fields': ('ip', 'forwarded_for', 'visitor_id', 'is_new_visitor', 'same_visitor',
                                'browser', 'os', 'device', 'is_bot', 'user_agent', 'referer', 'accept_language')}),
        ('Location', {'fields': ('country', 'country_code', 'region', 'city', 'isp', 'latitude', 'longitude',
                                 'map_link', 'timezone')}),
        ('Headers', {'fields': ('headers_pretty',)}),
        (None, {'fields': ('notified',)}),
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(description='Location', ordering='country')
    def location_display(self, obj):
        return obj.location or '—'

    @admin.display(description='Client')
    def client(self, obj):
        return ' · '.join(p for p in (obj.browser, obj.os, obj.device) if p) or '—'

    @admin.display(description='Visitor')
    def visitor_type(self, obj):
        if obj.is_bot:
            return 'Bot'
        return 'New' if obj.is_new_visitor else 'Returning'

    @admin.display(description='Headers')
    def headers_pretty(self, obj):
        return format_html('<pre style="white-space:pre-wrap;margin:0">{}</pre>', json.dumps(obj.headers, indent=2))

    @admin.display(description='All visits by this visitor')
    def same_visitor(self, obj):
        url = reverse('admin:visitors_visit_changelist') + f'?visitor_id={obj.visitor_id}'
        count = Visit.objects.filter(visitor_id=obj.visitor_id).count()
        return format_html('<a href="{}">{} visit(s)</a>', url, count)

    @admin.display(description='Map')
    def map_link(self, obj):
        if obj.latitude is None:
            return '—'
        return format_html('<a href="https://www.openstreetmap.org/?mlat={0}&mlon={1}#map=10/{0}/{1}" '
                           'target="_blank" rel="noopener">Open map</a>', obj.latitude, obj.longitude)


@admin.register(PushDevice)
class PushDeviceAdmin(admin.ModelAdmin):
    list_display = ('label', 'is_active', 'created_at', 'last_used_at')
    list_editable = ('is_active',)
    readonly_fields = ('token', 'created_at', 'last_used_at')

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context['title'] = 'Push devices — add one at /visitors/notifications/'
        return super().changelist_view(request, extra_context)

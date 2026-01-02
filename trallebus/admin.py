from django.contrib import admin
from unfold.admin import ModelAdmin  # <--- Unfold klassini import qilamiz
from .models import Bus, Transaction

@admin.register(Bus)
class BusAdmin(ModelAdmin):
    list_display = ['number', 'driver_name', 'display_ip']
    search_fields = ['number', 'driver_name', 'route']
    list_filter_submit = True  
    def display_ip(self, obj):
        return obj.route
    display_ip.short_description = "Kamera IP Manzili"


@admin.register(Transaction)
class TransactionAdmin(ModelAdmin):
    list_display = ['id', 'bus', 'passenger_count', 'created_at']
    list_display_links = ['id', 'bus']
    
    readonly_fields = ['synced_at'] 
    
    fields = ['bus', 'passenger_count', 'created_at', 'synced_at']
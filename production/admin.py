from django.contrib import admin
from django.utils.html import format_html
from django.db.models import Sum, Count
from .models import (
    Region, ProductionSite, WaterSource, Meter, MeterReading,
    ProductionTarget, DailyProduction, MonthlyProduction, WaterQualityTest
)


# -------------------------
# Region
# -------------------------
@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'is_active', 'site_count', 'created_at']
    list_filter = ['is_active']
    search_fields = ['name', 'code']
    readonly_fields = ['created_at', 'updated_at']

    def site_count(self, obj):
        return obj.production_sites.count()
    site_count.short_description = 'Production Sites'


# -------------------------
# Inlines
# -------------------------
class WaterSourceInline(admin.TabularInline):
    model = WaterSource
    extra = 1
    fields = ['name', 'code', 'source_type', 'depth_meters', 'yield_m3_per_hour', 'is_active']


class MeterInline(admin.TabularInline):
    model = Meter
    extra = 0
    fields = ['meter_type', 'meter_number', 'is_active', 'installation_date']


# -------------------------
# Production Site
# -------------------------
@admin.register(ProductionSite)
class ProductionSiteAdmin(admin.ModelAdmin):
    list_display = [
        'code', 'name', 'region', 'site_type', 'has_solar',
        'is_active', 'source_count', 'meter_count'
    ]
    list_filter = ['region', 'site_type', 'is_active', 'has_solar']
    search_fields = ['name', 'code']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [WaterSourceInline, MeterInline]

    def source_count(self, obj):
        count = obj.water_sources.count()
        return format_html(
            '<span style="color: {};">{}</span>',
            'green' if count > 0 else 'red',
            count
        )
    source_count.short_description = 'Water Sources'

    def meter_count(self, obj):
        return obj.meters.count()
    meter_count.short_description = 'Meters'


# -------------------------
# Water Source
# -------------------------
@admin.register(WaterSource)
class WaterSourceAdmin(admin.ModelAdmin):
    list_display = [
        'code', 'name', 'production_site', 'source_type',
        'depth_meters', 'is_active', 'meter_count'
    ]
    list_filter = ['production_site__region', 'production_site', 'source_type', 'is_active']
    search_fields = ['name', 'code', 'production_site__name']
    readonly_fields = ['created_at', 'updated_at']

    def meter_count(self, obj):
        return obj.meters.count()
    meter_count.short_description = 'Meters'


# -------------------------
# Meter Reading Inline
# -------------------------
class MeterReadingInline(admin.TabularInline):
    model = MeterReading
    extra = 0
    fields = ['reading_date', 'current_reading', 'consumption', 'is_validated', 'is_anomaly']
    readonly_fields = ['consumption']
    ordering = ['-reading_date']

    def get_queryset(self, request):
        return super().get_queryset(request)[:10]


# -------------------------
# Meter
# -------------------------
@admin.register(Meter)
class MeterAdmin(admin.ModelAdmin):
    list_display = [
        'meter_number', 'meter_type', 'production_site',
        'water_source', 'is_active', 'reading_count', 'last_reading_date'
    ]
    list_filter = ['meter_type', 'is_active', 'production_site__region', 'production_site']
    search_fields = ['meter_number', 'production_site__name', 'water_source__name']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [MeterReadingInline]

    def reading_count(self, obj):
        return obj.readings.count()
    reading_count.short_description = 'Readings'

    def last_reading_date(self, obj):
        last = obj.readings.first()
        return last.reading_date if last else '-'
    last_reading_date.short_description = 'Last Reading'


# -------------------------
# Meter Reading
# -------------------------
@admin.register(MeterReading)
class MeterReadingAdmin(admin.ModelAdmin):
    list_display = [
        'meter', 'reading_date', 'reading_time',
        'current_reading', 'consumption',
        'reading_method', 'validation_status', 'anomaly_flag'
    ]
    list_filter = [
        'reading_date', 'is_validated', 'is_anomaly',
        'reading_method', 'meter__production_site', 'meter__meter_type'
    ]
    search_fields = ['meter__meter_number', 'meter__production_site__name']
    readonly_fields = ['consumption', 'created_at', 'updated_at']
    date_hierarchy = 'reading_date'

    actions = ['validate_readings', 'flag_as_anomaly', 'unflag_anomaly']

    def validation_status(self, obj):
        if obj.is_validated:
            return format_html('<span style="color: {};">{}</span>', 'green', '✓ Validated')
        return format_html('<span style="color: {};">{}</span>', 'orange', 'Pending')
    validation_status.short_description = 'Status'

    def anomaly_flag(self, obj):
        if obj.is_anomaly:
            return format_html('<span style="color: {};">{}</span>', 'red', '⚠ Anomaly')
        return '-'
    anomaly_flag.short_description = 'Anomaly'

    def validate_readings(self, request, queryset):
        from django.utils import timezone
        updated = queryset.update(
            is_validated=True,
            validated_by=request.user.username,
            validated_at=timezone.now()
        )
        self.message_user(request, f'{updated} readings validated successfully.')

    def flag_as_anomaly(self, request, queryset):
        updated = queryset.update(is_anomaly=True)
        self.message_user(request, f'{updated} readings flagged as anomalies.')

    def unflag_anomaly(self, request, queryset):
        updated = queryset.update(is_anomaly=False)
        self.message_user(request, f'{updated} readings unflagged.')


# -------------------------
# Production Target
# -------------------------
@admin.register(ProductionTarget)
class ProductionTargetAdmin(admin.ModelAdmin):
    list_display = [
        'production_site', 'year', 'month',
        'water_abstraction_target_m3', 'total_power_target',
        'power_efficiency_target_kwh_per_m3'
    ]
    list_filter = ['year', 'month', 'production_site__region', 'production_site']
    search_fields = ['production_site__name', 'production_site__code']
    readonly_fields = ['created_at', 'updated_at']

    def total_power_target(self, obj):
        return f"{obj.total_power_target_kwh:,.2f} kWh"
    total_power_target.short_description = 'Total Power Target'


# -------------------------
# Daily Production
# -------------------------
@admin.register(DailyProduction)
class DailyProductionAdmin(admin.ModelAdmin):
    list_display = [
        'production_site', 'production_date', 'water_abstracted_m3',
        'total_power_kwh', 'power_efficiency_kwh_per_m3',
        'validation_status'
    ]
    list_filter = [
        'production_date', 'is_validated', 'is_complete',
        'production_site__region', 'production_site'
    ]
    search_fields = ['production_site__name', 'production_site__code']
    readonly_fields = [
        'water_available_for_sale_m3', 'total_power_kwh',
        'power_efficiency_kwh_per_m3', 'solar_percentage',
        'production_loss_percentage', 'created_at', 'updated_at'
    ]
    date_hierarchy = 'production_date'

    def validation_status(self, obj):
        if obj.is_validated:
            return format_html('<span style="color: {};">{}</span>', 'green', '✓ Validated')
        if obj.is_complete:
            return format_html('<span style="color: {};">{}</span>', 'blue', 'Complete')
        return format_html('<span style="color: {};">{}</span>', 'orange', 'Incomplete')
    validation_status.short_description = 'Status'


# -------------------------
# Monthly Production
# -------------------------
@admin.register(MonthlyProduction)
class MonthlyProductionAdmin(admin.ModelAdmin):
    list_display = [
        'production_site', 'year', 'month', 'water_abstracted_m3',
        'total_power_kwh', 'total_direct_costs',
        'realization_percent', 'finalization_status'
    ]
    list_filter = ['year', 'month', 'is_finalized', 'production_site__region']
    search_fields = ['production_site__name', 'production_site__code']
    readonly_fields = [
        'water_available_for_sale_m3', 'total_power_kwh',
        'power_efficiency_kwh_per_m3', 'solar_percentage',
        'production_loss_percentage', 'total_direct_costs',
        'power_cost_per_m3', 'power_cost_per_kwh',
        'total_cost_per_m3', 'water_abstraction_realization_percent',
        'created_at', 'updated_at'
    ]

    def realization_percent(self, obj):
        if obj.water_abstraction_realization_percent is not None:
            value = obj.water_abstraction_realization_percent
            color = 'green' if value >= 100 else 'orange' if value >= 80 else 'red'
            return format_html('<span style="color: {};">{:.1f}%</span>', color, value)
        return '-'
    realization_percent.short_description = 'Realization %'

    def finalization_status(self, obj):
        if obj.is_finalized:
            return format_html('<span style="color: {};">{}</span>', 'green', '✓ Finalized')
        return format_html('<span style="color: {};">{}</span>', 'orange', 'Draft')
    finalization_status.short_description = 'Status'


# -------------------------
# Water Quality Test
# -------------------------
@admin.register(WaterQualityTest)
class WaterQualityTestAdmin(admin.ModelAdmin):
    list_display = [
        'production_site', 'test_date', 'test_type',
        'test_location', 'parameter_tested',
        'test_result', 'compliance_status'
    ]
    list_filter = [
        'test_date', 'test_type', 'test_location',
        'is_compliant', 'production_site__region'
    ]
    search_fields = ['production_site__name', 'parameter_tested']
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'test_date'

    def compliance_status(self, obj):
        if obj.is_compliant:
            return format_html('<span style="color: {};">{}</span>', 'green', '✓ Compliant')
        return format_html('<span style="color: {};">{}</span>', 'red', '✗ Non-Compliant')
    compliance_status.short_description = 'Compliance'

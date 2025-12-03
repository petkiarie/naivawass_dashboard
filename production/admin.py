# production/admin.py

from django.contrib import admin
from django.utils.html import format_html
from django.db.models import Sum, Count
from .models import (
    Region, ProductionSite, WaterSource, Meter, MeterReading,
    ProductionTarget, DailyProduction, MonthlyProduction, WaterQualityTest
)


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'is_active', 'site_count', 'created_at']
    list_filter = ['is_active']
    search_fields = ['name', 'code']
    readonly_fields = ['created_at', 'updated_at']
    
    def site_count(self, obj):
        return obj.production_sites.count()
    site_count.short_description = 'Production Sites'


class WaterSourceInline(admin.TabularInline):
    model = WaterSource
    extra = 1
    fields = ['name', 'code', 'source_type', 'depth_meters', 'yield_m3_per_hour', 'is_active']


class MeterInline(admin.TabularInline):
    model = Meter
    extra = 0
    fields = ['meter_type', 'meter_number', 'is_active', 'installation_date']
    readonly_fields = []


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
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'code', 'region', 'site_type')
        }),
        ('Power Configuration', {
            'fields': ('has_solar', 'solar_capacity_kwh')
        }),
        ('Operational Status', {
            'fields': ('is_active', 'commissioned_date')
        }),
        ('Location', {
            'fields': ('latitude', 'longitude'),
            'classes': ('collapse',)
        }),
        ('Additional Information', {
            'fields': ('notes', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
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


@admin.register(WaterSource)
class WaterSourceAdmin(admin.ModelAdmin):
    list_display = [
        'code', 'name', 'production_site', 'source_type', 
        'depth_meters', 'is_active', 'meter_count'
    ]
    list_filter = ['production_site__region', 'production_site', 'source_type', 'is_active']
    search_fields = ['name', 'code', 'production_site__name']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('production_site', 'name', 'code', 'source_type')
        }),
        ('Specifications', {
            'fields': ('depth_meters', 'yield_m3_per_hour')
        }),
        ('Status', {
            'fields': ('is_active', 'commissioned_date', 'last_maintenance_date')
        }),
        ('Additional Information', {
            'fields': ('notes', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def meter_count(self, obj):
        return obj.meters.count()
    meter_count.short_description = 'Meters'


class MeterReadingInline(admin.TabularInline):
    model = MeterReading
    extra = 0
    fields = ['reading_date', 'current_reading', 'consumption', 'is_validated', 'is_anomaly']
    readonly_fields = ['consumption']
    ordering = ['-reading_date']
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs[:10]  # Show only last 10 readings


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
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('meter_type', 'meter_number', 'production_site', 'water_source')
        }),
        ('Specifications', {
            'fields': ('manufacturer', 'model', 'capacity', 'initial_reading')
        }),
        ('Status & Calibration', {
            'fields': (
                'is_active', 'installation_date', 
                'last_calibration_date', 'next_calibration_date'
            )
        }),
        ('Additional Information', {
            'fields': ('notes', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def reading_count(self, obj):
        return obj.readings.count()
    reading_count.short_description = 'Readings'
    
    def last_reading_date(self, obj):
        last_reading = obj.readings.first()
        if last_reading:
            return last_reading.reading_date
        return '-'
    last_reading_date.short_description = 'Last Reading'


@admin.register(MeterReading)
class MeterReadingAdmin(admin.ModelAdmin):
    list_display = [
        'meter', 'reading_date', 'reading_time', 'current_reading', 
        'consumption', 'reading_method', 'validation_status', 'anomaly_flag'
    ]
    list_filter = [
        'reading_date', 'is_validated', 'is_anomaly', 'reading_method',
        'meter__production_site', 'meter__meter_type'
    ]
    search_fields = ['meter__meter_number', 'meter__production_site__name']
    readonly_fields = ['consumption', 'created_at', 'updated_at']
    date_hierarchy = 'reading_date'
    
    fieldsets = (
        ('Reading Information', {
            'fields': ('meter', 'reading_date', 'reading_time')
        }),
        ('Values', {
            'fields': ('current_reading', 'previous_reading', 'consumption')
        }),
        ('Reading Details', {
            'fields': ('read_by', 'reading_method')
        }),
        ('Validation', {
            'fields': (
                'is_validated', 'validated_by', 'validated_at',
                'is_anomaly'
            )
        }),
        ('Additional Information', {
            'fields': ('notes', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    actions = ['validate_readings', 'flag_as_anomaly', 'unflag_anomaly']
    
    def validation_status(self, obj):
        if obj.is_validated:
            return format_html('<span style="color: green;">✓ Validated</span>')
        return format_html('<span style="color: orange;">Pending</span>')
    validation_status.short_description = 'Status'
    
    def anomaly_flag(self, obj):
        if obj.is_anomaly:
            return format_html('<span style="color: red;">⚠ Anomaly</span>')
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
    validate_readings.short_description = 'Validate selected readings'
    
    def flag_as_anomaly(self, request, queryset):
        updated = queryset.update(is_anomaly=True)
        self.message_user(request, f'{updated} readings flagged as anomalies.')
    flag_as_anomaly.short_description = 'Flag as anomaly'
    
    def unflag_anomaly(self, request, queryset):
        updated = queryset.update(is_anomaly=False)
        self.message_user(request, f'{updated} readings unflagged.')
    unflag_anomaly.short_description = 'Remove anomaly flag'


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
    
    fieldsets = (
        ('Period', {
            'fields': ('production_site', 'year', 'month')
        }),
        ('Water Production Targets', {
            'fields': (
                'water_abstraction_target_m3',
                'production_loss_target_m3',
                'production_loss_target_percent'
            )
        }),
        ('Power Consumption Targets', {
            'fields': (
                'power_grid_target_kwh',
                'power_solar_target_kwh',
                'power_efficiency_target_kwh_per_m3'
            )
        }),
        ('Cost Targets', {
            'fields': (
                'power_cost_per_m3_target',
                'power_cost_per_kwh_target'
            )
        }),
        ('Water Quality Targets', {
            'fields': (
                'chemical_tests_target',
                'biological_tests_target',
                'consumer_chemical_tests_target',
                'consumer_biological_tests_target'
            )
        }),
        ('Additional Information', {
            'fields': ('notes', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def total_power_target(self, obj):
        return f"{obj.total_power_target_kwh:,.2f} kWh"
    total_power_target.short_description = 'Total Power Target'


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
    
    fieldsets = (
        ('Production Information', {
            'fields': ('production_site', 'production_date')
        }),
        ('Water Production', {
            'fields': (
                'water_abstracted_m3',
                'production_loss_m3',
                'water_available_for_sale_m3'
            )
        }),
        ('Power Consumption', {
            'fields': (
                'power_grid_kwh',
                'power_solar_kwh',
                'total_power_kwh'
            )
        }),
        ('KPIs', {
            'fields': (
                'power_efficiency_kwh_per_m3',
                'solar_percentage',
                'production_loss_percentage'
            )
        }),
        ('Data Quality', {
            'fields': ('is_complete', 'is_validated')
        }),
        ('Additional Information', {
            'fields': ('notes', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    actions = ['validate_records']
    
    def validation_status(self, obj):
        if obj.is_validated:
            return format_html('<span style="color: green;">✓ Validated</span>')
        elif obj.is_complete:
            return format_html('<span style="color: blue;">Complete</span>')
        return format_html('<span style="color: orange;">Incomplete</span>')
    validation_status.short_description = 'Status'
    
    def validate_records(self, request, queryset):
        updated = queryset.update(is_validated=True)
        self.message_user(request, f'{updated} records validated successfully.')
    validate_records.short_description = 'Validate selected records'


@admin.register(MonthlyProduction)
class MonthlyProductionAdmin(admin.ModelAdmin):
    list_display = [
        'production_site', 'year', 'month', 'water_abstracted_m3',
        'total_power_kwh', 'total_direct_costs', 'realization_percent',
        'finalization_status'
    ]
    list_filter = [
        'year', 'month', 'is_finalized',
        'production_site__region', 'production_site'
    ]
    search_fields = ['production_site__name', 'production_site__code']
    readonly_fields = [
        'water_available_for_sale_m3', 'total_power_kwh',
        'power_efficiency_kwh_per_m3', 'solar_percentage',
        'production_loss_percentage', 'total_direct_costs',
        'power_cost_per_m3', 'power_cost_per_kwh',
        'total_cost_per_m3', 'water_abstraction_realization_percent',
        'created_at', 'updated_at'
    ]
    
    fieldsets = (
        ('Period', {
            'fields': ('production_site', 'year', 'month', 'closing_date')
        }),
        ('Water Production Actuals', {
            'fields': (
                'water_abstracted_m3',
                'production_loss_m3',
                'water_available_for_sale_m3'
            )
        }),
        ('Power Consumption Actuals', {
            'fields': (
                'power_grid_kwh',
                'power_solar_kwh',
                'total_power_kwh'
            )
        }),
        ('Efficiency KPIs', {
            'fields': (
                'power_efficiency_kwh_per_m3',
                'solar_percentage',
                'production_loss_percentage'
            )
        }),
        ('Cost Actuals', {
            'fields': (
                'power_costs',
                'repair_maintenance_costs',
                'abstraction_fee',
                'chemical_costs',
                'total_direct_costs'
            )
        }),
        ('Cost Per Unit', {
            'fields': (
                'power_cost_per_m3',
                'power_cost_per_kwh',
                'total_cost_per_m3'
            )
        }),
        ('Water Quality Actuals', {
            'fields': (
                'chemical_tests_production',
                'biological_tests_production',
                'chemical_tests_consumer',
                'biological_tests_consumer'
            )
        }),
        ('WHO Compliance', {
            'fields': (
                'who_compliance_chemical_production',
                'who_compliance_biological_production',
                'who_compliance_chemical_consumer',
                'who_compliance_biological_consumer'
            )
        }),
        ('Performance vs Target', {
            'fields': ('target', 'water_abstraction_realization_percent')
        }),
        ('Finalization', {
            'fields': ('is_finalized', 'finalized_by', 'finalized_at')
        }),
        ('Additional Information', {
            'fields': ('notes', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    actions = ['finalize_records']
    
    def realization_percent(self, obj):
        if obj.water_abstraction_realization_percent:
            value = obj.water_abstraction_realization_percent
            color = 'green' if value >= 100 else 'orange' if value >= 80 else 'red'
            return format_html(
                '<span style="color: {};">{:.1f}%</span>',
                color, value
            )
        return '-'
    realization_percent.short_description = 'Realization %'
    
    def finalization_status(self, obj):
        if obj.is_finalized:
            return format_html('<span style="color: green;">✓ Finalized</span>')
        return format_html('<span style="color: orange;">Draft</span>')
    finalization_status.short_description = 'Status'
    
    def finalize_records(self, request, queryset):
        from django.utils import timezone
        updated = queryset.update(
            is_finalized=True,
            finalized_by=request.user.username,
            finalized_at=timezone.now()
        )
        self.message_user(request, f'{updated} records finalized successfully.')
    finalize_records.short_description = 'Finalize selected records'


@admin.register(WaterQualityTest)
class WaterQualityTestAdmin(admin.ModelAdmin):
    list_display = [
        'production_site', 'test_date', 'test_type', 'test_location',
        'parameter_tested', 'test_result', 'compliance_status'
    ]
    list_filter = [
        'test_date', 'test_type', 'test_location', 'is_compliant',
        'production_site__region', 'production_site'
    ]
    search_fields = [
        'production_site__name', 'parameter_tested', 'lab_reference'
    ]
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'test_date'
    
    fieldsets = (
        ('Test Information', {
            'fields': (
                'production_site', 'test_date',
                'test_type', 'test_location'
            )
        }),
        ('Test Details', {
            'fields': (
                'parameter_tested',
                'test_result',
                'unit_of_measure',
                'who_standard'
            )
        }),
        ('Compliance', {
            'fields': ('is_compliant',)
        }),
        ('Testing Details', {
            'fields': ('tested_by', 'lab_reference')
        }),
        ('Additional Information', {
            'fields': ('notes', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def compliance_status(self, obj):
        if obj.is_compliant:
            return format_html('<span style="color: green;">✓ Compliant</span>')
        return format_html('<span style="color: red;">✗ Non-Compliant</span>')
    compliance_status.short_description = 'Compliance'
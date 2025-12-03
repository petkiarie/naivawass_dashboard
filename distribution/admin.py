# distribution/admin.py

from django.contrib import admin
from django.utils.html import format_html
from .models import (
    DistributionRegion, Zone, DMA, DistributionMeter, DistributionMeterReading,
    BillingCycle, CustomerBillingData, DailyDistribution, MonthlyDistribution,
    RegionalDistribution, TransmissionLoss, GlobalNRWPerformance
)


@admin.register(DistributionRegion)
class DistributionRegionAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'production_region', 'default_billing_day', 'zone_count', 'is_active']
    list_filter = ['is_active', 'production_region']
    search_fields = ['name', 'code']
    
    def zone_count(self, obj):
        return obj.zones.count()
    zone_count.short_description = 'Zones'


class ZoneInline(admin.TabularInline):
    model = Zone
    extra = 0
    fields = ['name', 'code', 'zone_type', 'number_of_connections', 'is_active']


@admin.register(Zone)
class ZoneAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'region', 'zone_type', 'number_of_connections', 'is_active']
    list_filter = ['region', 'zone_type', 'is_active']
    search_fields = ['name', 'code', 'region__name']


@admin.register(DMA)
class DMAAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'zone', 'number_of_connections', 'is_active']
    list_filter = ['zone__region', 'zone', 'is_active']
    search_fields = ['name', 'code', 'zone__name']


@admin.register(DistributionMeter)
class DistributionMeterAdmin(admin.ModelAdmin):
    list_display = ['meter_number', 'meter_location_type', 'zone', 'dma', 'is_active']
    list_filter = ['meter_location_type', 'zone__region', 'is_active']
    search_fields = ['meter_number', 'zone__name', 'dma__name']


@admin.register(DistributionMeterReading)
class DistributionMeterReadingAdmin(admin.ModelAdmin):
    list_display = ['meter', 'reading_date', 'volume_supplied', 'is_validated', 'is_anomaly']
    list_filter = ['reading_date', 'is_validated', 'is_anomaly', 'meter__zone__region']
    search_fields = ['meter__meter_number']
    date_hierarchy = 'reading_date'


@admin.register(BillingCycle)
class BillingCycleAdmin(admin.ModelAdmin):
    list_display = ['region', 'year', 'month', 'start_date', 'end_date', 'number_of_days', 'is_finalized']
    list_filter = ['year', 'month', 'region', 'is_finalized']
    search_fields = ['region__name']
    
    def number_of_days(self, obj):
        return obj.number_of_days
    number_of_days.short_description = 'Days'


@admin.register(CustomerBillingData)
class CustomerBillingDataAdmin(admin.ModelAdmin):
    list_display = [
        'zone', 'billing_cycle', 'total_volume_billed_m3',
        'number_of_active_connections', 'number_of_bills_generated'
    ]
    list_filter = ['billing_cycle__year', 'billing_cycle__month', 'zone__region']
    search_fields = ['zone__name']


@admin.register(DailyDistribution)
class DailyDistributionAdmin(admin.ModelAdmin):
    list_display = [
        'zone', 'distribution_date', 'volume_supplied_m3',
        'volume_billed_m3', 'nrw_percentage', 'is_validated'
    ]
    list_filter = ['distribution_date', 'is_validated', 'zone__region']
    search_fields = ['zone__name']
    date_hierarchy = 'distribution_date'


@admin.register(MonthlyDistribution)
class MonthlyDistributionAdmin(admin.ModelAdmin):
    list_display = [
        'zone', 'billing_cycle', 'volume_supplied_m3',
        'volume_billed_m3', 'nrw_percentage', 'is_finalized'
    ]
    list_filter = [
        'billing_cycle__year', 'billing_cycle__month',
        'zone__region', 'is_finalized'
    ]
    search_fields = ['zone__name']


@admin.register(RegionalDistribution)
class RegionalDistributionAdmin(admin.ModelAdmin):
    list_display = [
        'region', 'billing_cycle', 'volume_supplied_m3',
        'volume_billed_m3', 'nrw_percentage', 'is_finalized'
    ]
    list_filter = ['billing_cycle__year', 'billing_cycle__month', 'region', 'is_finalized']
    search_fields = ['region__name']


@admin.register(TransmissionLoss)
class TransmissionLossAdmin(admin.ModelAdmin):
    list_display = [
        'billing_cycle', 'water_available_from_production_m3',
        'water_available_to_distribution_m3', 'transmission_loss_percentage'
    ]
    list_filter = ['billing_cycle__year', 'billing_cycle__month']


@admin.register(GlobalNRWPerformance)
class GlobalNRWPerformanceAdmin(admin.ModelAdmin):
    list_display = [
        'billing_cycle', 'water_available_for_sale_m3',
        'volume_billed_to_customers_m3', 'global_nrw_percentage',
        'transmission_loss_percentage', 'regional_nrw_percentage'
    ]
    list_filter = ['billing_cycle__year', 'billing_cycle__month']
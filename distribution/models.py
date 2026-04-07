# distribution/models.py

from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from decimal import Decimal


class DistributionRegion(models.Model):
    """Distribution regions - can be linked to production regions"""
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    
    # Link to production region if applicable
    production_region = models.ForeignKey(
        'production.Region',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='distribution_regions',
        help_text="Linked production region"
    )
    
    # Billing cycle configuration
    default_billing_day = models.IntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(31)],
        help_text="Default day of month for billing cycle"
    )
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Distribution Region'
        verbose_name_plural = 'Distribution Regions'

    def __str__(self):
        return self.name


class Zone(models.Model):
    """Distribution zones within a region (e.g., CBD, CCCR, Lakeview)"""
    region = models.ForeignKey(
        DistributionRegion,
        on_delete=models.CASCADE,
        related_name='zones'
    )
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    
    # Zone characteristics
    zone_type = models.CharField(
        max_length=50,
        choices=[
            ('URBAN', 'Urban'),
            ('PERI_URBAN', 'Peri-Urban'),
            ('RURAL', 'Rural'),
            ('COMMERCIAL', 'Commercial'),
            ('INDUSTRIAL', 'Industrial')
        ],
        default='URBAN'
    )
    
    # Population and customer data
    estimated_population = models.IntegerField(null=True, blank=True)
    number_of_connections = models.IntegerField(default=0)
    
    # Geographic data
    area_km2 = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Area in square kilometers"
    )
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['region', 'name']
        verbose_name = 'Distribution Zone'
        verbose_name_plural = 'Distribution Zones'

    def __str__(self):
        return f"{self.region.code} - {self.name}"


class DMA(models.Model):
    """District Metered Area - smallest monitoring unit"""
    zone = models.ForeignKey(
        Zone,
        on_delete=models.CASCADE,
        related_name='dmas'
    )
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    
    # DMA characteristics
    number_of_connections = models.IntegerField(default=0)
    average_pressure_bar = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )
    
    # Expected consumption
    expected_daily_consumption_m3 = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['zone', 'name']
        verbose_name = 'DMA'
        verbose_name_plural = 'DMAs'

    def __str__(self):
        return f"{self.zone.code} - {self.name}"


class DistributionMeter(models.Model):
    """Meters for distribution network (zone/DMA inlet meters)"""
    METER_LOCATION_CHOICES = [
        ('ZONE_INLET', 'Zone Inlet'),
        ('DMA_INLET', 'DMA Inlet'),
        ('BULK_SUPPLY', 'Bulk Supply Point'),
        ('TRANSMISSION', 'Transmission Line'),
    ]
    
    meter_location_type = models.CharField(
        max_length=20,
        choices=METER_LOCATION_CHOICES
    )
    
    # Link to zone or DMA
    zone = models.ForeignKey(
        Zone,
        on_delete=models.CASCADE,
        related_name='meters',
        null=True,
        blank=True,
        help_text="For zone inlet meters"
    )
    dma = models.ForeignKey(
        DMA,
        on_delete=models.CASCADE,
        related_name='meters',
        null=True,
        blank=True,
        help_text="For DMA inlet meters"
    )
    
    meter_number = models.CharField(max_length=100, unique=True)
    
    # Meter specifications
    manufacturer = models.CharField(max_length=100, blank=True)
    model = models.CharField(max_length=100, blank=True)
    diameter_mm = models.IntegerField(
        null=True,
        blank=True,
        help_text="Meter diameter in millimeters"
    )
    
    # Meter status
    is_active = models.BooleanField(default=True)
    installation_date = models.DateField()
    last_calibration_date = models.DateField(null=True, blank=True)
    next_calibration_date = models.DateField(null=True, blank=True)
    
    # Initial reading
    initial_reading = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0
    )
    
    # Metadata
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['zone', 'meter_number']
        verbose_name = 'Distribution Meter'
        verbose_name_plural = 'Distribution Meters'

    def __str__(self):
        return f"{self.get_meter_location_type_display()} - {self.meter_number}"

    def clean(self):
        from django.core.exceptions import ValidationError
        # Zone/DMA inlet meters must be linked to a zone or DMA respectively
        if self.meter_location_type == 'ZONE_INLET' and not self.zone:
            raise ValidationError("Zone inlet meters must be linked to a zone")
        if self.meter_location_type == 'DMA_INLET' and not self.dma:
            raise ValidationError("DMA inlet meters must be linked to a DMA")


class DistributionMeterReading(models.Model):
    """Daily meter readings for distribution network"""
    meter = models.ForeignKey(
        DistributionMeter,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='readings'
    )
    reading_date = models.DateField()
    reading_time = models.TimeField(default=timezone.now)
    
    # Reading values
    current_reading = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(0)]
    )
    previous_reading = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        null=True,
        blank=True
    )
    volume_supplied = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Volume supplied (current - previous)"
    )
    
    # Reading details
    read_by = models.CharField(max_length=200, blank=True)
    reading_method = models.CharField(
        max_length=50,
        choices=[
            ('MANUAL', 'Manual Reading'),
            ('SCADA', 'SCADA/Automated'),
            ('ESTIMATED', 'Estimated')
        ],
        default='MANUAL'
    )
    
    # Validation
    is_validated = models.BooleanField(default=False)
    is_anomaly = models.BooleanField(default=False)
    validated_by = models.CharField(max_length=200, blank=True)
    validated_at = models.DateTimeField(null=True, blank=True)
    
    # Metadata
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-reading_date', '-reading_time']
        unique_together = [['meter', 'reading_date', 'reading_time']]
        indexes = [
            models.Index(fields=['meter', '-reading_date']),
            models.Index(fields=['reading_date']),
        ]
        verbose_name = 'Distribution Meter Reading'
        verbose_name_plural = 'Distribution Meter Readings'

    def __str__(self):
        return f"{self.meter.meter_number} - {self.reading_date}"

    def save(self, *args, **kwargs):
        # Calculate volume supplied
        if self.previous_reading is not None:
            self.volume_supplied = self.current_reading - self.previous_reading
        super().save(*args, **kwargs)


class BillingCycle(models.Model):
    """Billing cycle configuration for each region/period"""
    region = models.ForeignKey(
        DistributionRegion,
        on_delete=models.CASCADE,
        related_name='billing_cycles'
    )
    year = models.IntegerField()
    month = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)])
    
    # Billing period dates
    start_date = models.DateField(help_text="Start of billing cycle")
    end_date = models.DateField(help_text="End of billing cycle (closing date)")
    
    # Billing metadata
    billing_run_date = models.DateField(
        null=True,
        blank=True,
        help_text="Date when bills were generated"
    )
    is_finalized = models.BooleanField(default=False)
    
    # Metadata
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-year', '-month', 'region']
        unique_together = [['region', 'year', 'month']]
        verbose_name = 'Billing Cycle'
        verbose_name_plural = 'Billing Cycles'

    def __str__(self):
        return f"{self.region.code} - {self.year}-{self.month:02d} ({self.start_date} to {self.end_date})"

    @property
    def number_of_days(self):
        """Calculate number of days in billing cycle"""
        return (self.end_date - self.start_date).days + 1


class CustomerBillingData(models.Model):
    """Aggregated customer billing data per zone for a billing cycle"""
    zone = models.ForeignKey(
        Zone,
        on_delete=models.CASCADE,
        related_name='billing_data'
    )
    billing_cycle = models.ForeignKey(
        BillingCycle,
        on_delete=models.CASCADE,
        related_name='zone_billing_data'
    )
    
    # Billing summary
    total_volume_billed_m3 = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        help_text="Total volume billed to customers"
    )
    number_of_bills_generated = models.IntegerField(default=0)
    number_of_active_connections = models.IntegerField(default=0)
    
    # Revenue data (optional)
    total_revenue = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        null=True,
        blank=True
    )
    
    # Metadata
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-billing_cycle__year', '-billing_cycle__month', 'zone']
        unique_together = [['zone', 'billing_cycle']]
        verbose_name = 'Customer Billing Data'
        verbose_name_plural = 'Customer Billing Data'

    def __str__(self):
        return f"{self.zone.code} - {self.billing_cycle}"


class DailyDistribution(models.Model):
    """Daily distribution data per zone"""
    zone = models.ForeignKey(
        Zone,
        on_delete=models.CASCADE,
        related_name='daily_distribution'
    )
    distribution_date = models.DateField()
    
    # Water volumes
    volume_supplied_m3 = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        help_text="Total volume supplied to zone (from meters)"
    )
    
    # Calculated automatically if billing data available
    volume_billed_m3 = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        null=True,
        blank=True,
        help_text="Volume billed to customers (if available daily)"
    )
    
    # NRW calculation
    nrw_m3 = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Non-Revenue Water (supplied - billed)"
    )
    nrw_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )
    
    # Data quality
    is_complete = models.BooleanField(default=False)
    is_validated = models.BooleanField(default=False)
    
    # Metadata
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-distribution_date', 'zone']
        unique_together = [['zone', 'distribution_date']]
        indexes = [
            models.Index(fields=['zone', '-distribution_date']),
            models.Index(fields=['distribution_date']),
        ]
        verbose_name = 'Daily Distribution'
        verbose_name_plural = 'Daily Distribution'

    def __str__(self):
        return f"{self.zone.code} - {self.distribution_date}"

    def save(self, *args, **kwargs):
        # Calculate NRW if both supplied and billed are available
        if self.volume_billed_m3 is not None and self.volume_supplied_m3 > 0:
            self.nrw_m3 = self.volume_supplied_m3 - self.volume_billed_m3
            self.nrw_percentage = (self.nrw_m3 / self.volume_supplied_m3) * 100
        super().save(*args, **kwargs)


class MonthlyDistribution(models.Model):
    """Monthly distribution summary per zone based on billing cycle"""
    zone = models.ForeignKey(
        Zone,
        on_delete=models.CASCADE,
        related_name='monthly_distribution'
    )
    billing_cycle = models.ForeignKey(
        BillingCycle,
        on_delete=models.CASCADE,
        related_name='zone_distribution'
    )
    
    # Water volumes
    volume_supplied_m3 = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        help_text="Total volume supplied to zone during billing cycle"
    )
    volume_billed_m3 = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        help_text="Total volume billed to customers"
    )
    
    # NRW metrics
    nrw_m3 = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0
    )
    nrw_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )
    
    # Performance targets
    nrw_target_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )
    volume_supplied_target_m3 = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        null=True,
        blank=True
    )
    
    # Realization metrics
    volume_supplied_realization_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )
    nrw_realization_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Performance vs NRW target"
    )
    
    # Status
    is_finalized = models.BooleanField(default=False)
    finalized_by = models.CharField(max_length=200, blank=True)
    finalized_at = models.DateTimeField(null=True, blank=True)
    
    # Metadata
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-billing_cycle__year', '-billing_cycle__month', 'zone']
        unique_together = [['zone', 'billing_cycle']]
        verbose_name = 'Monthly Distribution'
        verbose_name_plural = 'Monthly Distribution'

    def __str__(self):
        return f"{self.zone.code} - {self.billing_cycle}"

    def save(self, *args, **kwargs):
        # Calculate NRW
        self.nrw_m3 = self.volume_supplied_m3 - self.volume_billed_m3
        if self.volume_supplied_m3 > 0:
            self.nrw_percentage = (self.nrw_m3 / self.volume_supplied_m3) * 100
        
        # Calculate realization percentages
        if self.volume_supplied_target_m3:
            self.volume_supplied_realization_percent = (
                self.volume_supplied_m3 / self.volume_supplied_target_m3 * 100
            )
        
        if self.nrw_target_percentage and self.nrw_percentage:
            # For NRW, lower is better, so realization is inverted
            self.nrw_realization_percent = (
                self.nrw_target_percentage / self.nrw_percentage * 100
            )
        
        super().save(*args, **kwargs)


class RegionalDistribution(models.Model):
    """Regional summary for a billing cycle"""
    region = models.ForeignKey(
        DistributionRegion,
        on_delete=models.CASCADE,
        related_name='regional_distribution'
    )
    billing_cycle = models.ForeignKey(
        BillingCycle,
        on_delete=models.CASCADE,
        related_name='regional_summary'
    )
    
    # Regional totals
    volume_supplied_m3 = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    volume_billed_m3 = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    nrw_m3 = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    nrw_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    # Targets
    nrw_target_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )
    
    # Status
    is_finalized = models.BooleanField(default=False)
    
    # Metadata
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-billing_cycle__year', '-billing_cycle__month', 'region']
        unique_together = [['region', 'billing_cycle']]
        verbose_name = 'Regional Distribution'
        verbose_name_plural = 'Regional Distribution'

    def __str__(self):
        return f"{self.region.code} - {self.billing_cycle}"

    def save(self, *args, **kwargs):
        # Calculate regional NRW
        self.nrw_m3 = self.volume_supplied_m3 - self.volume_billed_m3
        if self.volume_supplied_m3 > 0:
            self.nrw_percentage = (self.nrw_m3 / self.volume_supplied_m3) * 100
        super().save(*args, **kwargs)


class TransmissionLoss(models.Model):
    """Track water loss between production and distribution"""
    billing_cycle = models.ForeignKey(
        BillingCycle,
        on_delete=models.CASCADE,
        related_name='transmission_losses'
    )
    
    # Link to production data
    production_region = models.ForeignKey(
        'production.Region',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='transmission_losses'
    )
    
    # Volumes
    water_available_from_production_m3 = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        help_text="Water available for sale from production"
    )
    water_available_to_distribution_m3 = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        help_text="Water received at distribution network"
    )
    transmission_loss_m3 = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0
    )
    transmission_loss_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )
    
    # Metadata
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-billing_cycle__year', '-billing_cycle__month']
        unique_together = [['billing_cycle', 'production_region']]
        verbose_name = 'Transmission Loss'
        verbose_name_plural = 'Transmission Losses'

    def __str__(self):
        return f"{self.billing_cycle} - Transmission Loss"

    def save(self, *args, **kwargs):
        # Calculate transmission loss
        self.transmission_loss_m3 = (
            self.water_available_from_production_m3 - 
            self.water_available_to_distribution_m3
        )
        if self.water_available_from_production_m3 > 0:
            self.transmission_loss_percentage = (
                self.transmission_loss_m3 / 
                self.water_available_from_production_m3 * 100
            )
        super().save(*args, **kwargs)


class GlobalNRWPerformance(models.Model):
    """Overall system NRW performance (production to customer)"""
    billing_cycle = models.ForeignKey(
        BillingCycle,
        on_delete=models.CASCADE,
        related_name='global_nrw'
    )
    
    # Overall system volumes
    water_available_for_sale_m3 = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        help_text="From production"
    )
    volume_billed_to_customers_m3 = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0
    )
    global_nrw_m3 = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0
    )
    global_nrw_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )
    
    # Breakdown
    transmission_loss_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )
    regional_nrw_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )
    
    # Target
    global_nrw_target_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )
    
    # Metadata
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-billing_cycle__year', '-billing_cycle__month']
        unique_together = [['billing_cycle']]
        verbose_name = 'Global NRW Performance'
        verbose_name_plural = 'Global NRW Performance'

    def __str__(self):
        return f"Global NRW - {self.billing_cycle}"

    def save(self, *args, **kwargs):
        # Calculate global NRW
        self.global_nrw_m3 = (
            self.water_available_for_sale_m3 - 
            self.volume_billed_to_customers_m3
        )
        if self.water_available_for_sale_m3 > 0:
            self.global_nrw_percentage = (
                self.global_nrw_m3 / 
                self.water_available_for_sale_m3 * 100
            )
        super().save(*args, **kwargs)
from django.db import models
from django.utils import timezone

class Bus(models.Model):
    number = models.CharField(max_length=10, unique=True)
    route = models.CharField(max_length=100)
    driver_name = models.CharField(max_length=100)

    def __str__(self):
        return f"{self.number} - {self.route}"


class Transaction(models.Model):
    bus = models.ForeignKey(Bus, on_delete=models.SET_NULL, null=True, blank=True, related_name='transactions')
    created_at = models.DateTimeField(default=timezone.now) 
    passenger_count = models.IntegerField(default=0)
    synced_at = models.DateTimeField(auto_now_add=True)

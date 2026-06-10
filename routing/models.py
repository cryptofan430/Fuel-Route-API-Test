from django.db import models


class FuelStation(models.Model):
    opis_id = models.IntegerField(db_index=True)
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=128)
    state = models.CharField(max_length=2, db_index=True)
    retail_price = models.FloatField()
    latitude = models.FloatField(db_index=True)
    longitude = models.FloatField(db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=["latitude", "longitude"]),
            models.Index(fields=["state", "retail_price"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["opis_id"],
                name="unique_opis_station",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.city}, {self.state})"
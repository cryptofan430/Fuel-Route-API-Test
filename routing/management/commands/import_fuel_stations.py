import csv
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from routing.models import FuelStation
from routing.services.station_geocoder import geocode_station


class Command(BaseCommand):
    help = "Import fuel stations from the assessment CSV file."

    def add_arguments(self, parser):
        parser.add_argument(
            "--csv-path",
            default=str(settings.BASE_DIR / "fuel-prices-for-be-assessment.csv"),
            help="Path to the fuel prices CSV file.",
        )

    def handle(self, *args, **options):
        csv_path = Path(options["csv_path"])
        if not csv_path.exists():
            self.stderr.write(self.style.ERROR(f"CSV not found: {csv_path}"))
            return

        best_by_opis: dict[int, dict] = {}
        with csv_path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                opis_id = int(row["OPIS Truckstop ID"])
                price = float(row["Retail Price"])
                existing = best_by_opis.get(opis_id)
                if existing is None or price < existing["retail_price"]:
                    best_by_opis[opis_id] = {
                        "opis_id": opis_id,
                        "name": row["Truckstop Name"].strip(),
                        "address": row["Address"].strip(),
                        "city": row["City"].strip(),
                        "state": row["State"].strip().upper(),
                        "retail_price": price,
                    }

        FuelStation.objects.all().delete()
        stations: list[FuelStation] = []
        skipped = 0

        for record in best_by_opis.values():
            try:
                latitude, longitude = geocode_station(record["city"], record["state"])
            except KeyError:
                skipped += 1
                continue

            stations.append(
                FuelStation(
                    opis_id=record["opis_id"],
                    name=record["name"],
                    address=record["address"],
                    city=record["city"],
                    state=record["state"],
                    retail_price=record["retail_price"],
                    latitude=latitude,
                    longitude=longitude,
                )
            )

        FuelStation.objects.bulk_create(stations, batch_size=500)
        self.stdout.write(
            self.style.SUCCESS(
                f"Imported {len(stations)} fuel stations "
                f"({skipped} skipped, {len(best_by_opis)} unique OPIS IDs)."
            )
        )

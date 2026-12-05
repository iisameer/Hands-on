from django.core.management.base import BaseCommand
from django.db import transaction

from devices.models import Device


SEED_DEVICES = (
    ("RTR-801", "Chennai-Core-Router", "Router", "10.80.1.1", "Online", "Chennai"),
    ("RTR-802", "Bengaluru-Edge-Router", "Router", "10.80.2.1", "Online", "Bengaluru"),
    ("RTR-803", "Hyderabad-Branch-Router", "Router", "10.80.3.1", "Offline", "Hyderabad"),
    ("RTR-804", "Coimbatore-Edge-Router", "Router", "10.80.4.1", "Online", "Coimbatore"),
    ("RTR-805", "Mumbai-Backup-Router", "Router", "10.80.5.1", "Offline", "Mumbai"),
    ("SW-801", "Chennai-Access-Switch", "Switch", "10.80.1.11", "Online", "Chennai"),
    ("SW-802", "Bengaluru-Floor-Switch", "Switch", "10.80.2.11", "Online", "Bengaluru"),
    ("SW-803", "Hyderabad-Core-Switch", "Switch", "10.80.3.11", "Online", "Hyderabad"),
    ("SW-804", "Coimbatore-Access-Switch", "Switch", "10.80.4.11", "Offline", "Coimbatore"),
    ("SW-805", "Mumbai-Edge-Switch", "Switch", "10.80.5.11", "Online", "Mumbai"),
    ("SRV-801", "Chennai-App-Server", "Server", "10.80.1.21", "Online", "Chennai"),
    ("SRV-802", "Bengaluru-Database-Server", "Server", "10.80.2.21", "Online", "Bengaluru"),
    ("SRV-803", "Hyderabad-Backup-Server", "Server", "10.80.3.21", "Offline", "Hyderabad"),
    ("SRV-804", "Coimbatore-File-Server", "Server", "10.80.4.21", "Online", "Coimbatore"),
    ("SRV-805", "Mumbai-Monitoring-Server", "Server", "10.80.5.21", "Online", "Mumbai"),
)


class Command(BaseCommand):
    help = "Insert the repeatable 15-device NetPulse learner dataset."

    def handle(self, *args, **options) -> None:
        created_count = 0
        existing_count = 0

        with transaction.atomic():
            for device_id, name, device_type, ip_address, status, location in SEED_DEVICES:
                _device, created = Device.objects.get_or_create(
                    device_id=device_id,
                    defaults={
                        "device_name": name,
                        "device_type": device_type,
                        "ip_address": ip_address,
                        "status": status,
                        "location": location,
                    },
                )
                if created:
                    created_count += 1
                else:
                    existing_count += 1

        self.stdout.write(f"Created: {created_count}")
        self.stdout.write(f"Existing: {existing_count}")
        self.stdout.write(f"Current total: {Device.objects.count()}")
from io import StringIO

from django.contrib import admin
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase

from .admin import DeviceAdmin
from .management.commands.seed_devices import SEED_DEVICES
from .models import Device


def make_device(**overrides) -> Device:
	values = {
		"device_id": "RTR-900",
		"device_name": "Test Router",
		"device_type": "Router",
		"ip_address": "192.168.90.1",
		"location": "Test Lab",
	}
	values.update(overrides)
	return Device.objects.create(**values)


class DeviceModelTests(TestCase):
	def test_defaults_and_string_representation(self):
		device = make_device()
		self.assertEqual(device.status, "Online")
		self.assertEqual(str(device), "RTR-900 - Test Router")

	def test_device_id_is_unique(self):
		make_device()
		with self.assertRaises(IntegrityError):
			with transaction.atomic():
				make_device(device_name="Duplicate Router")

	def test_ip_address_uses_generic_ip_validation(self):
		device = Device(
			device_id="BAD-IP",
			device_name="Invalid Address",
			device_type="Router",
			ip_address="not-an-ip",
			location="Test Lab",
		)
		with self.assertRaises(ValidationError):
			device.full_clean()


class DeviceAdminTests(TestCase):
	def test_device_admin_registration_and_columns(self):
		self.assertTrue(admin.site.is_registered(Device))
		self.assertEqual(
			DeviceAdmin.list_display,
			("device_id", "device_name", "device_type", "ip_address", "status", "location"),
		)
		self.assertEqual(DeviceAdmin.ordering, ("device_id",))


class DashboardViewTests(TestCase):
	def test_dashboard_counts_and_add_device_admin_link(self):
		make_device(device_id="RTR-901", location="Chennai")
		make_device(
			device_id="SW-901",
			device_name="Floor Switch",
			device_type="Switch",
			ip_address="10.90.0.1",
			status="Offline",
			location="Chennai",
		)
		make_device(
			device_id="SRV-901",
			device_name="Metrics Server",
			device_type="Server",
			ip_address="10.90.0.2",
			location="Bengaluru",
		)

		response = self.client.get("/")

		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.context["total_devices"], 3)
		self.assertEqual(response.context["online_devices"], 2)
		self.assertEqual(response.context["offline_devices"], 1)
		self.assertEqual(response.context["location_count"], 2)
		self.assertContains(response, "/admin/devices/device/add/")

	def test_empty_inventory_renders_zero_totals(self):
		response = self.client.get("/")
		self.assertEqual(response.context["total_devices"], 0)
		self.assertEqual(response.context["online_devices"], 0)
		self.assertEqual(response.context["offline_devices"], 0)
		self.assertEqual(response.context["location_count"], 0)

	def test_inventory_search_filters_type_and_status_together(self):
		make_device(
			device_id="RTR-902",
			device_name="Chennai Edge Router",
			ip_address="192.168.92.1",
			location="Chennai",
		)
		make_device(
			device_id="RTR-903",
			device_name="Chennai Offline Router",
			ip_address="192.168.93.1",
			location="Chennai",
			status="Offline",
		)
		make_device(
			device_id="SW-902",
			device_name="Chennai Switch",
			device_type="Switch",
			ip_address="10.92.0.1",
			location="Chennai",
		)

		response = self.client.get(
			"/devices/",
			{"search": "Chennai", "device_type": "Router", "status": "Online"},
		)

		self.assertEqual(response.status_code, 200)
		self.assertEqual([device.device_id for device in response.context["devices"]], ["RTR-902"])

	def test_inventory_search_matches_ip_and_location(self):
		make_device(device_id="RTR-904", ip_address="192.168.94.1", location="Hyderabad")

		self.assertContains(self.client.get("/devices/?search=192.168.94"), "RTR-904")
		self.assertContains(self.client.get("/devices/?search=Hyderabad"), "RTR-904")

	def test_inventory_empty_state(self):
		response = self.client.get("/devices/?search=NoSuchDevice")
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, "No matching devices")


class DeviceSeedCommandTests(TestCase):
	def test_seed_counts_and_is_idempotent(self):
		first_output = StringIO()
		call_command("seed_devices", stdout=first_output)
		self.assertEqual(Device.objects.count(), 15)
		self.assertEqual(Device.objects.filter(status="Online").count(), 11)
		self.assertEqual(Device.objects.filter(status="Offline").count(), 4)
		self.assertEqual(Device.objects.values("location").distinct().count(), 5)
		self.assertEqual(Device.objects.values("device_type").distinct().count(), 3)

		second_output = StringIO()
		call_command("seed_devices", stdout=second_output)
		self.assertEqual(Device.objects.count(), 15)
		self.assertIn("Created: 0", second_output.getvalue())
		self.assertIn("Existing: 15", second_output.getvalue())

	def test_seed_preserves_existing_learner_record(self):
		original = make_device(
			device_id=SEED_DEVICES[0][0],
			device_name="Learner-Owned-Router",
			ip_address="10.99.0.1",
			location="Learner Lab",
			status="Offline",
		)

		output = StringIO()
		call_command("seed_devices", stdout=output)

		original.refresh_from_db()
		self.assertEqual(original.device_name, "Learner-Owned-Router")
		self.assertEqual(original.ip_address, "10.99.0.1")
		self.assertEqual(original.location, "Learner Lab")
		self.assertEqual(original.status, "Offline")
		self.assertEqual(Device.objects.count(), 15)
		self.assertIn("Created: 14", output.getvalue())
		self.assertIn("Existing: 1", output.getvalue())

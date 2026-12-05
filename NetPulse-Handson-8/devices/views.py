from django.db.models import Count, Q
from django.shortcuts import render
from django.urls import reverse

from .models import Device


def dashboard(request):
	context = {
		"total_devices": Device.objects.count(),
		"online_devices": Device.objects.filter(status="Online").count(),
		"offline_devices": Device.objects.filter(status="Offline").count(),
		"location_count": Device.objects.values("location").distinct().count(),
		"add_device_url": reverse("admin:devices_device_add"),
	}
	return render(request, "devices/dashboard.html", context)


def device_list(request):
	search = request.GET.get("search", "").strip()
	requested_type = request.GET.get("device_type", "").strip()
	requested_status = request.GET.get("status", "").strip()
	valid_types = {value for value, _label in Device.DEVICE_TYPE_CHOICES}
	valid_statuses = {value for value, _label in Device.STATUS_CHOICES}
	device_type = requested_type if requested_type in valid_types else ""
	status = requested_status if requested_status in valid_statuses else ""

	devices = Device.objects.all()
	if search:
		devices = devices.filter(
			Q(device_name__icontains=search)
			| Q(device_id__icontains=search)
			| Q(ip_address__icontains=search)
			| Q(location__icontains=search)
		)
	if device_type:
		devices = devices.filter(device_type=device_type)
	if status:
		devices = devices.filter(status=status)

	context = {
		"devices": devices.order_by("device_id"),
		"search": search,
		"selected_type": device_type,
		"selected_status": status,
		"device_types": Device.DEVICE_TYPE_CHOICES,
		"statuses": Device.STATUS_CHOICES,
		"add_device_url": reverse("admin:devices_device_add"),
	}
	return render(request, "devices/device_list.html", context)

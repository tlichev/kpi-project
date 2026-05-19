from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Device",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=255, unique=True)),
                ("hostname", models.CharField(max_length=255)),
                ("ip_address", models.GenericIPAddressField()),
                ("device_type", models.CharField(choices=[("router", "Router"), ("switch", "Switch"), ("firewall", "Firewall"), ("ap", "Access Point")], max_length=20)),
                ("location", models.CharField(blank=True, max_length=255)),
                ("is_active", models.BooleanField(default=True)),
                ("last_polled", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="SNMPCredential",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("version", models.CharField(choices=[("2c", "v2c"), ("v3", "v3")], default="2c", max_length=3)),
                ("community", models.CharField(blank=True, max_length=255)),
                ("username", models.CharField(blank=True, max_length=255)),
                ("auth_protocol", models.CharField(blank=True, max_length=10)),
                ("auth_passphrase", models.CharField(blank=True, max_length=255)),
                ("priv_protocol", models.CharField(blank=True, max_length=10)),
                ("priv_passphrase", models.CharField(blank=True, max_length=255)),
                ("port", models.PositiveIntegerField(default=161)),
                ("device", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="snmp_credential", to="devices.device")),
            ],
        ),
        migrations.CreateModel(
            name="Interface",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("if_index", models.PositiveIntegerField()),
                ("if_name", models.CharField(max_length=255)),
                ("if_alias", models.CharField(blank=True, max_length=255)),
                ("if_speed", models.BigIntegerField(default=0)),
                ("is_monitored", models.BooleanField(default=True)),
                ("device", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="interfaces", to="devices.device")),
            ],
            options={"ordering": ["if_index"], "unique_together": {("device", "if_index")}},
        ),
        migrations.CreateModel(
            name="KPIThreshold",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("metric_name", models.CharField(max_length=100)),
                ("warning_value", models.FloatField()),
                ("critical_value", models.FloatField()),
                ("comparison", models.CharField(choices=[("gt", "Greater than"), ("lt", "Less than")], default="gt", max_length=10)),
                ("device", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="thresholds", to="devices.device")),
            ],
            options={"unique_together": {("device", "metric_name")}},
        ),
    ]

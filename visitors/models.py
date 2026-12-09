from django.db import models


class Visit(models.Model):
    """One HTTP request to the site, with everything useful about who made it."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    visitor_id = models.CharField(max_length=36, db_index=True, help_text="Anonymous ID kept in a cookie, to spot returning visitors")
    is_new_visitor = models.BooleanField(default=False)

    # Request
    method = models.CharField(max_length=10)
    path = models.TextField(db_index=True)
    query_string = models.TextField(blank=True)
    full_url = models.TextField()
    status_code = models.PositiveSmallIntegerField(null=True)
    response_ms = models.PositiveIntegerField(null=True, help_text="Server time to build the response")
    is_secure = models.BooleanField(default=False)
    username = models.CharField(max_length=150, blank=True, help_text="Set when a logged-in user made the request")

    # Client
    ip = models.GenericIPAddressField(null=True, db_index=True)
    forwarded_for = models.TextField(blank=True)
    user_agent = models.TextField(blank=True)
    browser = models.CharField(max_length=40, blank=True)
    os = models.CharField(max_length=40, blank=True)
    device = models.CharField(max_length=20, blank=True)
    is_bot = models.BooleanField(default=False)
    referer = models.TextField(blank=True)
    accept_language = models.CharField(max_length=255, blank=True)
    headers = models.JSONField(default=dict, help_text="All request headers (cookies and auth headers are hidden)")

    # Location (looked up from the IP in the background)
    country = models.CharField(max_length=80, blank=True)
    country_code = models.CharField(max_length=4, blank=True)
    region = models.CharField(max_length=80, blank=True)
    city = models.CharField(max_length=80, blank=True)
    isp = models.CharField(max_length=150, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    timezone = models.CharField(max_length=60, blank=True)

    notified = models.BooleanField(default=False, help_text="A push notification was sent for this visit")

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.ip} {self.method} {self.path}"

    @property
    def location(self):
        return ", ".join(p for p in (self.city, self.country) if p)


class PushDevice(models.Model):
    """A browser that receives visit notifications through Firebase Cloud Messaging."""

    token = models.TextField(unique=True)
    label = models.CharField(max_length=120, blank=True, help_text="Browser / OS this token came from")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.label or f"Device {self.pk}"

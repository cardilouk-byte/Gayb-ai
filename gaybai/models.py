from django.db import models

from school.models import User


class Conversation(models.Model):
    """Istorik konvèsasyon GAYB AI pou chak itilizatè."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="conversations")
    role = models.CharField(max_length=8, choices=[("user", "Admin"), ("assistant", "GAYB")])
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class AuditLog(models.Model):
    """Jounal odit: ki moun ki fè ki aksyon, kilè, sou ki done, ki rezilta."""

    user = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="audit_logs")
    action = models.CharField(max_length=60)
    arguments = models.TextField(blank=True)
    status = models.CharField(max_length=20)  # ok / failed / refused / confirmed
    detail = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Journal d'audit"


class PendingAction(models.Model):
    """Aksyon GAYB AI ki tann konfimasyon iman itilizatè a."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="pending_actions")
    tool = models.CharField(max_length=60)
    arguments = models.TextField()  # JSON
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

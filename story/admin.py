from django.contrib import admin

from .models import Concept, ModelCall, StoryBrief


@admin.register(StoryBrief)
class StoryBriefAdmin(admin.ModelAdmin):
    list_display = ("topic", "age_group", "genre", "mood", "created_at")


@admin.register(Concept)
class ConceptAdmin(admin.ModelAdmin):
    list_display = ("title", "brief", "selected", "similarity", "created_at")
    list_filter = ("selected",)


@admin.register(ModelCall)
class ModelCallAdmin(admin.ModelAdmin):
    list_display = ("provider", "model", "task", "input_tokens", "output_tokens", "cost", "created_at")

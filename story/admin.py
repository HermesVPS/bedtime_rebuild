from django.contrib import admin

from .models import (Chapter, CharacterBible, Concept, ModelCall, PromptPack,
                     SettingBible, StoryBrief, StoryDevelopment)


@admin.register(StoryBrief)
class StoryBriefAdmin(admin.ModelAdmin):
    list_display = ("topic", "age_group", "genre", "mood", "created_at")


@admin.register(Concept)
class ConceptAdmin(admin.ModelAdmin):
    list_display = ("title", "brief", "selected", "similarity", "created_at")
    list_filter = ("selected",)


@admin.register(StoryDevelopment)
class StoryDevelopmentAdmin(admin.ModelAdmin):
    list_display = ("concept", "provider", "model", "created_at")


@admin.register(Chapter)
class ChapterAdmin(admin.ModelAdmin):
    list_display = ("number", "title", "development", "created_at")
    list_filter = ("development",)


@admin.register(CharacterBible)
class CharacterBibleAdmin(admin.ModelAdmin):
    list_display = ("development", "provider", "model", "created_at")


@admin.register(SettingBible)
class SettingBibleAdmin(admin.ModelAdmin):
    list_display = ("development", "provider", "model", "created_at")


@admin.register(PromptPack)
class PromptPackAdmin(admin.ModelAdmin):
    list_display = ("development", "provider", "model", "created_at")


@admin.register(ModelCall)
class ModelCallAdmin(admin.ModelAdmin):
    list_display = ("provider", "model", "task", "input_tokens", "output_tokens", "cost", "created_at")

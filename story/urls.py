from django.urls import path

from . import views

app_name = "story"

urlpatterns = [
    path("", views.ideate, name="ideate"),
    path("brief/<int:brief_id>/", views.brief, name="brief"),
    path("select/<int:concept_id>/", views.select, name="select"),
    path("development/<int:concept_id>/", views.development, name="development"),
    path("book/<int:development_id>/", views.book, name="book"),
    path("bibles/<int:development_id>/", views.bibles, name="bibles"),
    path("prompts/<int:development_id>/", views.prompts, name="prompts"),
    path("story-object/<int:development_id>.json", views.story_object_json, name="story_object_json"),
]

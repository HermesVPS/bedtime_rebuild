from django.db import models


class StoryBrief(models.Model):
    """What the user wants a story about — the input to ideation."""

    topic = models.CharField(max_length=255, help_text="Story topic or theme")
    age_group = models.CharField(max_length=20, default="4-6")
    genre = models.CharField(max_length=50, default="fantasy adventure")
    mood = models.CharField(max_length=50, default="cozy bedtime")
    lessons = models.CharField(max_length=255, blank=True, default="", help_text="Comma-separated")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.topic} ({self.age_group})"


class Concept(models.Model):
    """A single generated story concept (title + logline)."""

    brief = models.ForeignKey(StoryBrief, on_delete=models.CASCADE, related_name="concepts")
    title = models.CharField(max_length=255)
    logline = models.TextField()
    selected = models.BooleanField(default=False)
    duplicate_of = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="duplicates")
    similarity = models.FloatField(default=0.0)
    embedding = models.JSONField(null=True, blank=True,
                                 help_text="Semantic embedding (title+logline) for repeat detection")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class StoryDevelopment(models.Model):
    """Phase 2: a selected concept developed into characters, settings,
    themes, and a chapter-by-chapter plot outline."""

    concept = models.OneToOneField(Concept, on_delete=models.CASCADE, related_name="development")
    characters = models.JSONField(default=list)      # [{"name","role","age","appearance","personality","motivation"}]
    settings = models.JSONField(default=list)        # [{"name","description","mood"}]
    themes = models.JSONField(default=list)          # ["courage", ...]
    plot_outline = models.JSONField(default=list)    # [{"chapter":1,"title":"...","summary":"..."}]
    provider = models.CharField(max_length=30, blank=True, default="")
    model = models.CharField(max_length=100, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Development for {self.concept.title}"


class Chapter(models.Model):
    """Phase 3: one written chapter of the book (prose)."""

    development = models.ForeignKey(StoryDevelopment, on_delete=models.CASCADE, related_name="chapters")
    number = models.PositiveIntegerField()
    title = models.CharField(max_length=200)
    content = models.TextField()
    provider = models.CharField(max_length=30, blank=True, default="")
    model = models.CharField(max_length=100, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["number"]
        unique_together = [("development", "number")]

    def __str__(self):
        return f"Ch {self.number}: {self.title}"


class ModelCall(models.Model):
    """One LLM call, for cost tracking while pressure-testing models."""

    provider = models.CharField(max_length=30)
    model = models.CharField(max_length=100)
    task = models.CharField(max_length=100, blank=True, default="")
    input_tokens = models.IntegerField(default=0)
    output_tokens = models.IntegerField(default=0)
    cost = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.provider}/{self.model} {self.task} ${self.cost:.5f}"

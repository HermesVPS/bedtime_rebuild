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


class CharacterBible(models.Model):
    """Phase 4: canonical character reference profiles for illustration + narration.

    Each character carries the story-object contract fields: visual_description,
    personality, voice_style, continuity_notes, image_prompt (a reference portrait
    prompt that every later scene illustration is conditioned on).
    """

    development = models.OneToOneField(StoryDevelopment, on_delete=models.CASCADE,
                                       related_name="character_bible")
    characters = models.JSONField(default=list)
    provider = models.CharField(max_length=30, blank=True, default="")
    model = models.CharField(max_length=100, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Character bible for {self.development.concept.title}"


class SettingBible(models.Model):
    """Phase 5: canonical place profiles plus the consolidated story setting.

    `settings` is the per-place list (name, description, mood, visual_description,
    image_prompt); `setting` is the single story-object {"description",
    "image_prompt"} world summary that travels with the book.
    """

    development = models.OneToOneField(StoryDevelopment, on_delete=models.CASCADE,
                                       related_name="setting_bible")
    settings = models.JSONField(default=list)
    setting = models.JSONField(default=dict)
    provider = models.CharField(max_length=30, blank=True, default="")
    model = models.CharField(max_length=100, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Setting bible for {self.development.concept.title}"


class PromptPack(models.Model):
    """Phase 6: the written book segmented into illustrated scenes.

    One entry per scene: number, chapter, heading (<=40 chars), text (verbatim
    chapter prose), image_prompt and image_to_video_prompt. This is the prompt
    source for the image + video phases and the scenes of the story object.
    """

    development = models.OneToOneField(StoryDevelopment, on_delete=models.CASCADE,
                                       related_name="prompt_pack")
    scenes = models.JSONField(default=list)
    provider = models.CharField(max_length=30, blank=True, default="")
    model = models.CharField(max_length=100, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Prompt pack for {self.development.concept.title} ({len(self.scenes)} scenes)"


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

from django import forms

from .models import StoryBrief

AGE_CHOICES = [("2-4", "2-4"), ("4-6", "4-6"), ("6-8", "6-8"), ("8-10", "8-10")]
GENRE_CHOICES = [
    ("fantasy adventure", "Fantasy Adventure"),
    ("animal tales", "Animal Tales"),
    ("science exploration", "Science Exploration"),
    ("friendship story", "Friendship Story"),
    ("fairy tale", "Fairy Tale"),
    ("magical realism", "Magical Realism"),
]
MOOD_CHOICES = [
    ("cozy bedtime", "Cozy Bedtime"),
    ("whimsical", "Whimsical"),
    ("gentle", "Gentle"),
    ("adventurous", "Adventurous"),
    ("magical", "Magical"),
    ("heartwarming", "Heartwarming"),
]
PROVIDER_CHOICES = [
    ("deepseek", "DeepSeek (cheapest)"),
    ("openai", "OpenAI"),
    ("gemini", "Gemini"),
    ("perplexity", "Perplexity"),
    ("openrouter", "OpenRouter"),
]


class IdeationForm(forms.ModelForm):
    age_group = forms.ChoiceField(choices=AGE_CHOICES, initial="4-6", label="Age group")
    genre = forms.ChoiceField(choices=GENRE_CHOICES, initial="fantasy adventure", label="Genre")
    mood = forms.ChoiceField(choices=MOOD_CHOICES, initial="cozy bedtime", label="Mood")
    count = forms.IntegerField(min_value=1, max_value=20, initial=10, label="How many concepts")
    provider = forms.ChoiceField(choices=PROVIDER_CHOICES, initial="deepseek",
                                 required=False, label="Model provider")

    class Meta:
        model = StoryBrief
        fields = ["topic", "age_group", "genre", "mood", "lessons"]
        widgets = {
            "topic": forms.TextInput(attrs={"placeholder": "e.g. courage, the ocean, a lost kite"}),
            "lessons": forms.TextInput(attrs={"placeholder": "e.g. kindness, patience (comma-separated)"}),
        }

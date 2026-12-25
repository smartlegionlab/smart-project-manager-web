from django import forms

from core.models import SiteConfig


class SiteConfigForm(forms.ModelForm):
    class Meta:
        model = SiteConfig
        fields = [
            'name',
            'description',
            'email',
            'registration_enabled',
            'email_verification_enabled',
            'two_factor_enabled',
            'password_reset_enabled',
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
        }

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if not name:
            raise forms.ValidationError('Application name is required.')
        return name

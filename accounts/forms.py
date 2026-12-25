from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

User = get_user_model()


class RegisterForm(forms.ModelForm):
    password = forms.CharField(label='Password', widget=forms.PasswordInput, required=True)
    password_confirm = forms.CharField(label='Confirm password', widget=forms.PasswordInput, required=True)

    class Meta:
        model = User
        fields = ['email', 'first_name', 'last_name']
        labels = {
            'email': 'Email address',
            'first_name': 'First name',
            'last_name': 'Last name',
        }

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('This email address is already registered.')
        return email

    def clean_first_name(self):
        value = self.cleaned_data['first_name'].strip()
        if not value:
            raise ValidationError('First name is required.')
        return value

    def clean_last_name(self):
        value = self.cleaned_data['last_name'].strip()
        if not value:
            raise ValidationError('Last name is required.')
        return value

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('password')
        confirm = cleaned.get('password_confirm')
        if password and confirm and password != confirm:
            self.add_error('password_confirm', 'Passwords do not match.')
        if password:
            try:
                validate_password(password)
            except ValidationError as exc:
                self.add_error('password', exc)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    email = forms.EmailField(label='Email address', widget=forms.EmailInput(attrs={'autofocus': True}))
    password = forms.CharField(label='Password', widget=forms.PasswordInput)

    def clean_email(self):
        return self.cleaned_data['email'].strip().lower()


class ResendVerificationForm(forms.Form):
    email = forms.EmailField(label='Email address')

    def clean_email(self):
        return self.cleaned_data['email'].strip().lower()


class PasswordForgotForm(forms.Form):
    email = forms.EmailField(label='Email address')

    def clean_email(self):
        return self.cleaned_data['email'].strip().lower()


class PasswordResetForm(forms.Form):
    new_password = forms.CharField(label='New password', widget=forms.PasswordInput)
    new_password_confirm = forms.CharField(label='Confirm new password', widget=forms.PasswordInput)

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('new_password')
        confirm = cleaned.get('new_password_confirm')
        if password and confirm and password != confirm:
            self.add_error('new_password_confirm', 'Passwords do not match.')
        if password:
            try:
                validate_password(password, self.user)
            except ValidationError as exc:
                self.add_error('new_password', exc)
        return cleaned


class PasswordChangeForm(forms.Form):
    old_password = forms.CharField(label='Current password', widget=forms.PasswordInput)
    new_password = forms.CharField(label='New password', widget=forms.PasswordInput)
    new_password_confirm = forms.CharField(label='Confirm new password', widget=forms.PasswordInput)

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_old_password(self):
        password = self.cleaned_data['old_password']
        if not self.user.check_password(password):
            raise ValidationError('Current password is incorrect.')
        return password

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('new_password')
        confirm = cleaned.get('new_password_confirm')
        if password and confirm and password != confirm:
            self.add_error('new_password_confirm', 'Passwords do not match.')
        if password:
            try:
                validate_password(password, self.user)
            except ValidationError as exc:
                self.add_error('new_password', exc)
        return cleaned


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'bio']
        labels = {
            'first_name': 'First name',
            'last_name': 'Last name',
            'bio': 'About',
        }
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 4, 'maxlength': 500}),
        }

    def clean_first_name(self):
        value = self.cleaned_data['first_name'].strip()
        if not value:
            raise ValidationError('First name is required.')
        return value

    def clean_last_name(self):
        value = self.cleaned_data['last_name'].strip()
        if not value:
            raise ValidationError('Last name is required.')
        return value


class AccountDeleteForm(forms.Form):
    password = forms.CharField(label='Password', widget=forms.PasswordInput)
    confirmation = forms.CharField(label='Type DELETE to confirm')

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_password(self):
        password = self.cleaned_data['password']
        if not self.user.check_password(password):
            raise ValidationError('Password is incorrect.')
        return password

    def clean_confirmation(self):
        value = self.cleaned_data['confirmation'].strip()
        if value != 'DELETE':
            raise ValidationError('Type DELETE exactly to confirm account removal.')
        return value


class Enable2FAForm(forms.Form):
    verification_code = forms.CharField(
        max_length=6,
        min_length=6,
        label='Verification code',
        widget=forms.TextInput(attrs={'placeholder': 'Enter the 6-digit code', 'autocomplete': 'one-time-code'}),
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_verification_code(self):
        code = self.cleaned_data['verification_code'].strip()
        if not self.user.verify_totp(code):
            raise ValidationError('Invalid verification code. Please try again.')
        return code


class Disable2FAForm(forms.Form):
    password = forms.CharField(label='Password', widget=forms.PasswordInput)

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_password(self):
        password = self.cleaned_data['password']
        if not self.user.check_password(password):
            raise ValidationError('Password is incorrect.')
        return password


class TwoFactorLoginForm(forms.Form):
    code = forms.CharField(
        max_length=16,
        label='Authentication code',
        widget=forms.TextInput(attrs={'placeholder': 'TOTP or backup code', 'autocomplete': 'one-time-code'}),
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_code(self):
        code = self.cleaned_data['code'].strip()
        if self.user.verify_totp(code):
            return code
        if self.user.verify_backup_code(code):
            return code
        raise ValidationError('Invalid authentication code. Please try again.')

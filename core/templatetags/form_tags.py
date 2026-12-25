from django import forms
from django import template

register = template.Library()


@register.filter
def form_control(field):
    widget = field.field.widget
    if isinstance(widget, forms.CheckboxInput):
        css_class = 'uk-checkbox'
    elif isinstance(widget, forms.Select):
        css_class = 'uk-select'
    elif isinstance(widget, forms.Textarea):
        css_class = 'uk-textarea'
    else:
        css_class = 'uk-input'
    existing = widget.attrs.get('class', '')
    widget.attrs['class'] = f'{existing} {css_class}'.strip()
    if field.errors:
        widget.attrs['class'] += ' uk-form-danger'
    return field

from django import forms

from projects.models import Idea, Priority, Project, Subtask, Task


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ['name', 'description', 'author', 'link']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4, 'maxlength': 2000}),
        }
        labels = {
            'name': 'Project name',
            'description': 'Description',
            'author': 'Author',
            'link': 'Link',
        }

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if not name:
            raise forms.ValidationError('Project name is required.')
        return name

    def clean_link(self):
        link = self.cleaned_data.get('link', '').strip()
        return link


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ['title', 'description', 'priority', 'due_date']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4, 'maxlength': 2000}),
            'due_date': forms.DateInput(attrs={'type': 'date'}),
        }
        labels = {
            'title': 'Task title',
            'description': 'Description',
            'priority': 'Priority',
            'due_date': 'Due date',
        }

    def clean_title(self):
        title = self.cleaned_data['title'].strip()
        if not title:
            raise forms.ValidationError('Task title is required.')
        return title


class SubtaskForm(forms.ModelForm):
    class Meta:
        model = Subtask
        fields = ['title', 'priority']
        labels = {
            'title': 'Subtask title',
            'priority': 'Priority',
        }

    def clean_title(self):
        title = self.cleaned_data['title'].strip()
        if not title:
            raise forms.ValidationError('Subtask title is required.')
        return title


class IdeaForm(forms.ModelForm):
    class Meta:
        model = Idea
        fields = ['text']
        widgets = {
            'text': forms.Textarea(attrs={'rows': 3, 'maxlength': 500}),
        }
        labels = {'text': 'Idea'}

    def clean_text(self):
        text = self.cleaned_data['text'].strip()
        if not text:
            raise forms.ValidationError('Idea text is required.')
        return text


class QuickAddForm(forms.Form):
    title = forms.CharField(max_length=100)
    priority = forms.ChoiceField(choices=Priority.choices, required=False)

    def clean_title(self):
        title = self.cleaned_data['title'].strip()
        if not title:
            raise forms.ValidationError('Title is required.')
        return title

    def clean_priority(self):
        return self.cleaned_data.get('priority') or Priority.LOW


class QuickIdeaForm(forms.Form):
    text = forms.CharField(max_length=500)

    def clean_text(self):
        text = self.cleaned_data['text'].strip()
        if not text:
            raise forms.ValidationError('Idea text is required.')
        return text

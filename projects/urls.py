from django.urls import path

from projects import views

app_name = 'projects'

urlpatterns = [
    path('', views.overview_view, name='overview'),
    path('new/', views.project_create_view, name='create'),
    path('search/', views.search_view, name='search'),
    path('export/', views.export_json_view, name='export'),
    path('import/', views.import_json_view, name='import'),
    path('ideas/', views.idea_list_view, name='ideas'),
    path('ideas/new/', views.idea_create_view, name='idea_create'),
    path('ideas/quick-add/', views.idea_quick_add_view, name='idea_quick_add'),
    path('ideas/<int:pk>/edit/', views.idea_update_view, name='idea_update'),
    path('ideas/<int:pk>/delete/', views.idea_delete_view, name='idea_delete'),
    path('ideas/<int:pk>/to-project/', views.idea_to_project_view, name='idea_to_project'),
    path('ideas/<int:pk>/to-task/', views.idea_to_task_view, name='idea_to_task'),
    path('tasks/<int:pk>/', views.task_detail_view, name='task_detail'),
    path('tasks/<int:pk>/edit/', views.task_update_view, name='task_update'),
    path('tasks/<int:pk>/delete/', views.task_delete_view, name='task_delete'),
    path('tasks/<int:pk>/toggle/', views.task_toggle_view, name='task_toggle'),
    path('tasks/<int:pk>/subtasks/new/', views.subtask_create_view, name='subtask_create'),
    path('tasks/<int:pk>/quick-subtask/', views.quick_subtask_view, name='quick_subtask'),
    path('subtasks/<int:pk>/edit/', views.subtask_update_view, name='subtask_update'),
    path('subtasks/<int:pk>/delete/', views.subtask_delete_view, name='subtask_delete'),
    path('subtasks/<int:pk>/toggle/', views.subtask_toggle_view, name='subtask_toggle'),
    path('<int:pk>/', views.project_detail_view, name='detail'),
    path('<int:pk>/edit/', views.project_update_view, name='update'),
    path('<int:pk>/delete/', views.project_delete_view, name='delete'),
    path('<int:pk>/tasks/new/', views.task_create_view, name='task_create'),
    path('<int:pk>/quick-task/', views.quick_task_view, name='quick_task'),
    path('<int:pk>/export/markdown/', views.export_markdown_view, name='export_markdown'),
]

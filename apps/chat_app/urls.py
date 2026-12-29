from django.urls import path
from .views import ask_graph_rag

urlpatterns = [
    path('ask/', ask_graph_rag, name='ask_graph_rag'),
]

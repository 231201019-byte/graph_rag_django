from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt # Жаңы импорт
from .services.graph_engine import run_query

@csrf_exempt # Бул сап CSRF текшерүүсүн өчүрөт
def ask_graph_rag(request):
    if request.method == 'POST':
        # Эгер суроо curl'ден -d "query=..." деп келсе:
        query = request.POST.get('query')
        
        # Эгер суроо JSON форматында келсе, аны да иштетүү үчүн:
        if not query and request.body:
            import json
            data = json.loads(request.body)
            query = data.get('query')

        if query:
            response = run_query(query)
            return JsonResponse({'status': 'success', 'answer': response})
        
        return JsonResponse({'status': 'error', 'message': 'Суроо табылган жок'}, status=400)
    
    return JsonResponse({'status': 'error', 'message': 'Бир гана POST суроолору кабыл алынат'}, status=405)

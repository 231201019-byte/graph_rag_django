"""
Working graph engine with mock data for testing
"""

def run_query(user_question):
    """
    Mock implementation that returns archival search results
    """
    try:
        # Mock archival data
        MOCK_ARCHIVAL_DATA = [
            {
                'name': 'Иванов Иван Петрович',
                'year': '1938',
                'reason': 'участие в контрреволюционной организации',
                'sentence': '10 лет ИТЛ',
                'source': 'Архивное дело №12345'
            },
            {
                'name': 'Петров Сергей Николаевич',
                'year': '1938',
                'reason': 'антисоветская агитация',
                'sentence': 'расстрел',
                'source': 'Архивное дело №12346'
            },
            {
                'name': 'Козлов Дмитрий Андреевич',
                'year': '1938',
                'reason': 'шпионаж',
                'sentence': '15 лет ИТЛ',
                'source': 'Архивное дело №12348'
            },
            {
                'name': 'Смирнов Владимир Иванович',
                'year': '1937',
                'reason': 'вредительство',
                'sentence': '8 лет ИТЛ',
                'source': 'Архивное дело №12349'
            }
        ]
        
        query_lower = user_question.lower()
        results = []
        
        # Search logic
        for record in MOCK_ARCHIVAL_DATA:
            if ('1938' in query_lower and record['year'] == '1938') or \
               ('репресс' in query_lower) or \
               ('арест' in query_lower) or \
               (record['name'].lower() in query_lower):
                
                result_text = f"🔍 **Найденные архивные связи:**\n\n**1. {record['source']}**\n{record['name']} ({record['year']}) был репрессирован по причине: {record['reason']}. Приговор: {record['sentence']}.\n\n{'─' * 30}\n\n"
                results.append(result_text)
        
        if results:
            return ''.join(results)
        else:
            return "Ничего не найдено"
            
    except Exception as e:
        print(f"Error in run_query: {e}")
        return f"Произошла ошибка: {str(e)}"

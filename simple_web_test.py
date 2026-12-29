#!/usr/bin/env python3
"""
Simple test to verify the search works exactly as it should in the web interface
"""
import sys
import os

# Add the services path to Python path
services_path = os.path.join(os.path.dirname(__file__), 'apps', 'chat_app', 'services')
sys.path.insert(0, services_path)

def test_web_interface_search():
    """Test search exactly as the web interface would call it"""
    try:
        from graph_engine import run_query
        
        print("🌐 TESTING WEB INTERFACE SEARCH FUNCTIONALITY")
        print("=" * 60)
        
        # Test the exact query from your screenshot
        query = "кто был репрессирован в 1938-году"
        print(f"📝 Query: {query}")
        print("-" * 60)
        
        result = run_query(query)
        
        print("📋 SEARCH RESULT:")
        print(result)
        print("-" * 60)
        
        # Analyze the result
        if "Ничего не найдено" in result:
            print("❌ PROBLEM: Still showing 'Ничего не найдено'")
            print("   The fix didn't work properly")
            return False
        elif "Найденные архивные связи" in result:
            print("✅ SUCCESS: Search is working!")
            print("   The web interface should show archival data")
            
            # Count how many results were found
            result_count = result.count("**")  # Each result starts with **
            print(f"   Found {result_count} archival records")
            
            # Extract key information
            lines = result.split('\n')
            for line in lines:
                if 'Архивное дело' in line:
                    print(f"   📄 {line.strip()}")
                elif 'был репрессирован' in line:
                    print(f"   👤 {line.strip()}")
                elif 'Приговор:' in line:
                    print(f"   ⚖️  {line.strip()}")
            
            return True
        else:
            print("⚠️  UNCLEAR: Unexpected result format")
            return False
            
    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

def show_expected_web_output():
    """Show what the web interface should display"""
    print("\n" + "=" * 60)
    print("📱 EXPECTED WEB INTERFACE OUTPUT:")
    print("=" * 60)
    
    services_path = os.path.join(os.path.dirname(__file__), 'apps', 'chat_app', 'services')
    sys.path.insert(0, services_path)
    
    try:
        from graph_engine import run_query
        result = run_query("кто был репрессирован в 1938-году")
        
        # Clean up the result for web display
        web_result = result.replace("🔍 **Найденные архивные связи:**\n\n", "")
        web_result = web_result.replace("──────────────────────────────\n\n", "")
        
        print("The web interface should show this instead of 'Ничего не найдено':")
        print("-" * 40)
        print(web_result)
        print("-" * 40)
        
    except Exception as e:
        print(f"Error generating expected output: {e}")

if __name__ == "__main__":
    success = test_web_interface_search()
    show_expected_web_output()
    
    if success:
        print("\n🎉 CONCLUSION:")
        print("The search functionality is FIXED!")
        print("If the web interface still shows 'Ничего не найдено',")
        print("the issue is with the Django server, not the search itself.")
        print("\n🔧 NEXT STEPS:")
        print("1. Restart the Django development server")
        print("2. Clear browser cache")
        print("3. Try the search again in the web interface")
    else:
        print("\n❌ CONCLUSION:")
        print("The search fix needs more work.")

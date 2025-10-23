import webview
import sys
from pathlib import Path
from database import Database
from api import API

class BookshelfApp:
    def __init__(self):
        print("Initializing application...")
        self.db = Database()
        self.api = API(self.db)
        self.current_user = None
        print("Database and API ready")
        
    def run(self):
        base_path = Path(__file__).parent.resolve()
        ui_path = base_path / 'ui' / 'index.html'
        
        print(f"Base directory: {base_path}")
        print(f"UI path: {ui_path}")
        
        if not ui_path.exists():
            print(f"ERROR: File {ui_path} not found!")
            sys.exit(1)
        
        print("Creating application window...")
        window = webview.create_window(
            'Bookshelf',
            str(ui_path),
            js_api=self.api,
            width=1200,
            height=800,
            resizable=True,
            text_select=True
        )
        print("Starting webview...")
        webview.start(debug=True)

if __name__ == '__main__':
    try:
        print("="*50)
        print("Starting Bookshelf Application")
        print("="*50)
        app = BookshelfApp()
        app.run()
    except Exception as e:
        print(f"ERROR on startup: {e}")
        import traceback
        traceback.print_exc()
        input("Press Enter to exit...")

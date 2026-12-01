"""
Run with:
    python run.py

App will be available at http://127.0.0.1:5000
Health check: http://127.0.0.1:5000/api/health
"""

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)

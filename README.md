# Async Document Processing

This is a FastAPI application that processes documents asynchronously using Celery and Redis.

## Prerequisites

- Python 3.8+
- Redis server
- PostgreSQL (Optional: Application will fall back to SQLite if DB credentials are not provided)

## Setup Instructions

1. **Clone the Repository and enter the directory**
   ```bash
   cd Async-Document-Processing
   ```

2. **Create a Virtual Environment and Install Dependencies**
   ```bash
   python -m venv venv
   source venv/bin/activate  
   On Windows use: venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Set Up Environment Variables**
   Update the `.env` file in the root directory with your Database and Redis credentials.

4. **Start the Redis Server**
   Ensure you have a Redis instance running. If using Docker, you can spin one up quickly:
   ```bash
   docker run -p 6379:6379 -d redis
   ```

5. **Start the FastAPI Application**
   ```bash
   uvicorn app.main:app --reload
   ```

6. **Start the Celery Worker**
   In a new terminal window (with your virtual environment activated), start the background worker:
   ```bash
   celery -A app.worker.celery_app worker --loglevel=info
   ```

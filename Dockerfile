FROM mcr.microsoft.com/playwright/python:v1.40.0-jammy

WORKDIR /app

# Copy requirements and install python packages
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Playwright browsers are pre-installed in the base image, but we can verify or install chromium specifically
RUN playwright install chromium

# Copy source code
COPY . .

# Expose Streamlit dashboard port
EXPOSE 8504

# Start Streamlit application
ENTRYPOINT ["streamlit", "run", "app.py", "--server.port=8504", "--server.address=0.0.0.0"]

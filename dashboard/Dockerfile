FROM python:3.13-slim
RUN pip install --no-cache-dir altair==6.4.0 cassandra-driver==3.30.1 pandas==3.1.2 streamlit==1.69.0
WORKDIR /app
COPY app.py queries.py zones.json /app/
COPY .streamlit /app/.streamlit
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.headless=true", "--browser.gatherUsageStats=false"]

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8501
CMD ["sh", "-c", "ls data/corpus/*.txt >/dev/null 2>&1 || python -m agreg.corpus; streamlit run app.py --server.address=0.0.0.0"]

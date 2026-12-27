FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 DATABASE_URL=sqlite:////data/oqas.db SCHEDULER_ENABLED=1
WORKDIR /app
COPY deployment/requirements.txt deployment/requirements.txt
RUN pip install --no-cache-dir -r deployment/requirements.txt
COPY src ./src
WORKDIR /app/src
RUN mkdir -p /data
VOLUME /data
EXPOSE 8000
# one worker: the auto-submit scheduler must run once. Set SECRET_KEY when running: docker run -e SECRET_KEY=... 
CMD ["sh", "-c", "flask --app app seed && gunicorn -w 1 -b 0.0.0.0:8000 app:app"]

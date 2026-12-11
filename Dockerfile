FROM python:3.11-slim
WORKDIR /opt/ribbonline
ENV PYTHONPATH=/opt/ribbonline/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY src/ src/
COPY examples/ examples/
EXPOSE 8080
CMD ["python", "-m", "ribbonline", "--work", "/state", "serve", "--host", "0.0.0.0"]

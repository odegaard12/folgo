FROM python:3.13-alpine
WORKDIR /app
COPY requisitos.txt .
# arreglos de seguridad de Alpine que la imagen base aún no trae
RUN apk upgrade --no-cache
RUN pip install --no-cache-dir -r requisitos.txt && adduser -D -u 1000 folgo && install -d -o folgo -m 700 /datos
COPY folgo folgo
USER folgo
ENV FOLGO_DATOS=/datos FOLGO_ESCUCHA=0.0.0.0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8080
HEALTHCHECK --interval=60s --timeout=5s CMD wget -qO- http://127.0.0.1:8080/salud || exit 1
ENTRYPOINT ["python", "-m", "folgo"]
CMD ["servir"]

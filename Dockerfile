FROM python:3.12-slim
WORKDIR /app
COPY . .
ENV RUN_BOT_INLINE=1
EXPOSE 8095
CMD ["python", "-u", "server.py"]

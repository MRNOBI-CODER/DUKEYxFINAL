FROM nikolaik/python-nodejs:python3.11-nodejs20

RUN apt-get update && apt-get install -y --no-install-recommends \
    git aria2 curl ffmpeg libopus0 \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip3 install --no-cache-dir --upgrade pip \
    && pip3 install --no-cache-dir -r requirements.txt

COPY . .
RUN chmod +x start
CMD ["bash", "start"]

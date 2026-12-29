FROM python:3.11-slim

WORKDIR /app

# Install system dependencies including JavaScript runtime and fonts
RUN apt-get update && apt-get install -y \
    ffmpeg \
    curl \
    unzip \
    fontconfig \
    fonts-dejavu-core \
    fonts-liberation \
    fonts-horai-umefont \
    fonts-takao-gothic \
    fonts-wqy-zenhei \
    fonts-beng \
    fonts-khmeros \
    fonts-nanum \
    fonts-thai-tlwg \
    && rm -rf /var/lib/apt/lists/*

# Install deno (needed for yt-dlp JavaScript execution)
RUN curl -fsSL https://deno.land/x/install/install.sh | sh
ENV PATH="/root/.deno/bin:$PATH"

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Install yt-dlp from GitHub master — PyPI releases lag behind YouTube's player JS changes.
# [default] adds yt-dlp-ejs, the matching scripts that solve YouTube's JavaScript challenges.
RUN pip install --no-cache-dir "yt-dlp[default] @ https://github.com/yt-dlp/yt-dlp/archive/refs/heads/master.tar.gz"

COPY . .

EXPOSE 8003
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003"]

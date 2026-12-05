# The NLI service, apart from the app (#16): about 360 MB of RAM, so it fits a 512 MB free host.
# Build: docker build -f nli.Dockerfile -t pricing-nli .
FROM python:3.14-slim
WORKDIR /nli
COPY nli-requirements.txt ./
RUN pip install --no-cache-dir -r nli-requirements.txt
COPY src/pricing_agent/nli_server.py ./
ENV NLI_MODEL_DIR=/nli/model HOST=0.0.0.0 PORT=8765
# The model goes into the image, so a cold start after sleep does not download it again.
RUN python nli_server.py download
EXPOSE 8765
CMD ["python", "nli_server.py"]
